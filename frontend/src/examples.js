import { promptExample } from "./promptExample.js";

// Synthetic examples for the Compress page.

function logExample() {
  const lines = [];
  for (let i = 0; i < 48; i += 1) {
    const s = String(i % 60).padStart(2, "0");
    lines.push(`2026-12-14 10:0${Math.floor(i / 12)}:${s} INFO  api-7 GET /v1/orders 200 in ${38 + (i % 5)}ms user=u${1200 + (i % 7)}`);
    if (i % 8 === 0) lines.push(`2026-12-14 10:0${Math.floor(i / 12)}:${s} DEBUG api-7 cache hit orders:list ratio=0.9${i % 10}`);
    if (i === 30) lines.push(`2026-12-14 10:02:${s} WARN  api-7 GET /v1/orders 200 in 2384ms user=u1204 slow query on orders_idx`);
    if (i === 41) lines.push(`2026-12-14 10:03:${s} ERROR api-7 POST /v1/payments 502 upstream timeout provider=paygate attempt=3`);
  }
  return lines.join("\n");
}

const DOCUMENT = `Northwind Office Policy: Remote Work and Equipment (updated 1 December 2026)

Northwind supports flexible work. Most roles may work remotely up to three days a week, agreed with their manager. Teams choose shared office days so that people who come in are not alone. Customer-facing roles in the London and Pune offices keep an in-office rota that their team lead publishes each Friday.

Equipment. Every employee receives a laptop, a monitor and a headset on their first day. Remote workers may also claim a one-off home office allowance of 300 euros for a desk or chair, with receipts submitted through the expenses tool within 60 days of purchase. Broken equipment is replaced by IT; lost equipment is replaced once, and a second loss within a year is charged at half the replacement cost.

Security. Laptops must use full-disk encryption and lock after five minutes. Company data may not be stored on personal devices. Public Wi-Fi is allowed only with the company VPN switched on. Report a lost device to security within 24 hours.

Travel to the office. Travel between home and the usual office is not reimbursed. Travel to a different office for a planned team event is reimbursed at standard rates, booked through the travel portal at least 14 days ahead where possible.

Working abroad. Employees may work from another country for up to 20 working days a year, with manager and HR approval requested at least four weeks in advance. Some countries are excluded for tax or security reasons; HR keeps the current list.

Questions about this policy go to the People team.

How much is the home office allowance, and how long do I have to claim it?`;

const SUPPORT_BOT = `You are the support assistant for Brightline Internet. Answer only from the context below. If the answer is not in the context, say you don't know and offer to connect the customer to a human. Never share internal ticket numbers. Keep answers under 80 words.

Context:
Brightline offers three home plans: Basic (100 Mbps, 25 euros a month), Plus (500 Mbps, 35 euros a month) and Max (1 Gbps, 45 euros a month). All plans include a router and unlimited data. Installation is free for contracts of 12 months or longer; otherwise it costs 60 euros. Customers can change plan once a month from the account page, and the new speed starts within two hours. Brightline's support line is open from 8:00 to 22:00 every day. Outages are listed on the status page, which updates every five minutes. If an outage lasts more than 24 hours, customers receive one day's credit for every day affected, applied automatically to the next bill. Customers who move house can take their plan with them if the new address is covered; the coverage checker is on the website. Late payment adds a 5 euro fee after 14 days. Brightline does not offer business plans in this region.

Customer question: The outage in my area has lasted since Monday and it is now Thursday. Do I get any credit on my bill?`;

// What the two tools hold before anyone types. Compress opens with the log, because a short sentence has little to cut.
export const STARTER_TEXT = "Please, kindly summarize the report in order to save time.";
export const LOG_EXAMPLE = logExample();

export const EXAMPLES = [
  promptExample,
  { id: "logs", label: "Server log", hint: "Repeated lines collapse; every warning and error stays.", text: LOG_EXAMPLE },
  { id: "document", label: "Document + question", hint: "Keeps the sentences that answer the question.", text: DOCUMENT },
  { id: "support", label: "Support-bot prompt", hint: "Check how Auto handles a prompt with multiple constraints.", text: SUPPORT_BOT },
];
