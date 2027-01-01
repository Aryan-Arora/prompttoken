// "Asha Rao" -> "AR", "asha" -> "A", no name -> first letter of the email.
export function initials({ name, email }) {
  const words = (name || "").trim().split(/\s+/).filter(Boolean);
  const picked = words.length > 1 ? [words[0], words.at(-1)] : [words[0] || email || "?"];
  return picked.map((word) => Array.from(word)[0]).join("").toUpperCase();
}
