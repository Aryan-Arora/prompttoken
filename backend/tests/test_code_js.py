"""Shortening functions in pasted JavaScript and TypeScript (app/code_js.py)."""
import pytest

from app import code_js, code_shrink
from app.services import compress_prompt

FILE = '''import { db } from "./db";

// totals for one cart
export function cartTotal(items: Item[]): number {
  let sum = 0;
  for (const item of items) {
    sum += lineTotal(item);
  }
  return sum;
}

const lineTotal = (item: Item) => {
  const price = item.price * item.quantity;
  const off = discountFor(item);
  return price - off;
};

function discountFor(item: Item): number {
  if (!item.coupon) {
    return 0;
  }
  return item.price * item.coupon.rate;
}

export async function saveCart(id: string, items: Item[]) {
  const row = { id, items: JSON.stringify(items) };
  await db.insert("carts", row);
  await db.audit("cart.saved", id);
}

export const CartRow = React.memo(({ item }: Props) => {
  const [open, setOpen] = useState(false);
  const label = `${item.name} × ${item.quantity}`;
  return <Row open={open} onClick={() => setOpen(!open)}>{label}</Row>;
});

export class CartStore<T extends Item> extends Store {
  #cache = new Map<string, T[]>();

  constructor(private readonly url: string) {
    super();
    this.#cache.clear();
    this.url = url;
  }

  async load(id: string): Promise<T[]> {
    const hit = this.#cache.get(id);
    if (hit) return hit;
    return this.fetchCart(id);
  }

  async fetchCart(id: string): Promise<T[]> {
    const response = await fetch(`${this.url}/${id}`);
    const rows = await response.json();
    return rows as T[];
  }

  remove = async (id: string) => {
    this.#cache.delete(id);
    await fetch(`${this.url}/${id}`, { method: "DELETE" });
    this.emit("removed", id);
  };
}
'''


def shorten(prompt, level="aggressive", query=""):
    return compress_prompt(prompt, method="auto", level=level, tokenizer_ids=["gpt-4o"], query=query)


def body(name):
    """The text of one function in FILE, from its body's opening brace to its end."""
    f = next(f for f in code_js.functions(FILE) if f.name == name)
    return FILE[f.start:f.end]


def test_named_function_and_everything_it_uses_stay_whole():
    out = shorten(f"Why does cartTotal ignore the coupon?\n\n```ts\n{FILE}```\n")
    small = out["compressed"]
    for name in ("cartTotal", "lineTotal", "discountFor"):
        assert body(name) in small
    assert set(out["auto"]["code_shrunk"]["functions"]) == {
        "saveCart", "CartRow", "constructor", "load", "fetchCart", "remove"}
    assert "export async function saveCart(id: string, items: Item[]) { /* body omitted */ }" in small
    assert "async fetchCart(id: string): Promise<T[]> { /* body omitted */ }" in small
    assert "// totals for one cart" in small and "#cache = new Map<string, T[]>();" in small
    assert any(w["code"] == "functions_shortened" for w in out["warnings"])
    inside = small.split("```ts\n")[1].split("```")[0]
    assert code_js.parse(inside) is not None


def test_a_method_brings_its_constructor_and_the_methods_it_calls():
    functions = shorten(f"load returns stale carts, why?\n\n```tsx\n{FILE}```")["auto"]["code_shrunk"]["functions"]
    assert not {"load", "fetchCart", "constructor"} & set(functions)
    assert {"cartTotal", "saveCart", "CartRow", "remove"} <= set(functions)


def test_wrapped_component_and_class_field_can_be_asked_about():
    assert body("CartRow") in shorten(f"CartRow does not open.\n\n```tsx\n{FILE}```")["compressed"]
    assert body("remove") in shorten(f"The `remove` handler fails.\n\n```tsx\n{FILE}```")["compressed"]


def test_error_stack_names_the_function():
    stack = ("TypeError: Cannot read properties of undefined (reading 'rate')\n"
             "    at discountFor (/srv/shop/src/cart.ts:22:35)\n    at lineTotal (/srv/shop/src/cart.ts:14:15)\n")
    out = shorten(f"Fix this.\n\n{stack}\n```ts\n{FILE}```\n")
    assert body("discountFor") in out["compressed"] and body("lineTotal") in out["compressed"]
    assert "saveCart" in out["auto"]["code_shrunk"]["functions"]
    # the stack directly above the file, no fence around either
    joined = code_shrink.plan(stack + FILE, "aggressive", [{"start": 0, "end": len(stack + FILE)}])
    assert "slice:saveCart" in {kind for *_, kind in joined}


@pytest.mark.parametrize("level", ["light", "medium"])
def test_only_aggressive_shortens(level):
    assert FILE.strip() in shorten(f"Why does cartTotal ignore the coupon?\n\n```ts\n{FILE}```", level)["compressed"]


@pytest.mark.parametrize("prompt", [
    "Review this file.\n\n```ts\n" + FILE + "```",                                # no function named
    "Why is cartTotal wrong?\n\n```ts\n" + FILE.replace("return sum;\n}", "return sum;") + "```",  # does not parse
    "Why is cartTotal wrong?\n\n```java\n" + FILE + "```",                        # labelled as another language
])
def test_left_whole_when_unsure(prompt):
    assert shorten(prompt)["auto"]["code_shrunk"]["functions"] == []


def test_question_in_its_own_field_counts():
    out = shorten(f"```ts\n{FILE}```", query="what does saveCart write?")
    assert body("saveCart") in out["compressed"]


def test_protected_function_is_not_shortened():
    prompt = f"Why does cartTotal ignore the coupon?\n\n```ts\n{FILE}```"
    start = prompt.index("const row =")
    out = compress_prompt(prompt, method="auto", level="aggressive", tokenizer_ids=["gpt-4o"],
                          protected_spans=[{"start": start, "end": start + 9}])
    assert body("saveCart") in out["compressed"]


def test_unnamed_callbacks_stay_and_named_functions_inside_them_are_found():
    source = '''(function () {
  app.get("/x", async (req, res) => {
    const a = 1;
    const b = 2;
    res.send(render(a, b));
  });
  function render(a, b) {
    const s = a + b;
    const t = s * 2;
    return `é${t}`;
  }
  module.exports.other = function () {
    const q = "é";
    log(q);
    return q;
  };
})();
'''
    found = {f.name: f for f in code_js.functions(source)}
    assert set(found) == {"render", "other"}
    assert source[found["other"].start:found["other"].end].startswith('{\n    const q = "é"')
    edits = code_shrink.plan(source, "aggressive", [{"start": 0, "end": len(source)}], hint="render is wrong")
    assert [e[3] for e in edits] == ["slice:other"]
    assert 'app.get("/x", async (req, res) => {\n    const a = 1;' in code_shrink.apply(source, edits)


def test_without_the_parser_code_is_left_whole(monkeypatch):
    monkeypatch.setattr(code_js, "_parsers", lambda: [])
    assert shorten(f"Why does cartTotal ignore the coupon?\n\n```ts\n{FILE}```")["auto"]["code_shrunk"]["functions"] == []


def test_file_pasted_without_a_fence_is_one_piece():
    """Lines such as "Links extends LinksDef<Entities>," do not look like code on their own; repeated
    ones were dropped from unfenced TypeScript at every level (found 2026-12-25)."""
    generic = """export type Row<
  Name extends keyof Entities,
  Links extends LinksDef<Entities>,
> = Pick<Entities[Name], Links>;

export type Rows<
  Name extends keyof Entities,
  Links extends LinksDef<Entities>,
> = Row<Name, Links>[];
"""
    pasted = generic + FILE.rstrip()
    assert pasted in shorten(f"Why does cartTotal ignore the coupon?\n\n{pasted}\n", "medium")["compressed"]
    small = shorten(f"Why does cartTotal ignore the coupon?\n\n{pasted}\n")
    assert generic in small["compressed"] and body("cartTotal") in small["compressed"]
    assert "saveCart" in small["auto"]["code_shrunk"]["functions"]


def test_compiled_file_is_not_taken_for_an_article():
    """Long export chains look like prose to the line detector; such a file went to sentence
    selection and lost statements (found in a real npm package, 2026-12-25)."""
    names = [f"createInstantRouteHandler{i}" for i in range(40)]
    source = "\n".join(['Object.defineProperty(exports, "__esModule", { value: true });',
                        " = ".join(f"exports.{n}" for n in names) + " = void 0;",
                        'const version_ts_1 = require("./version.js");',
                        'Object.defineProperty(exports, "version", { enumerable: true, get: function () { return version_ts_1.version; } });'])
    out = shorten(f"Why does get fail?\n\n{source}\n", "medium")
    assert source in out["compressed"]
