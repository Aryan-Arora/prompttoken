// Which price list to show first: rupees in India, dollars everywhere else. The server answers with
// the visitor's country when it knows it; until then, and when it doesn't, the device's time zone is
// the hint. This only changes what is displayed: the billing country at checkout sets the charge.
function indianTimeZone() {
  try {
    return ["Asia/Kolkata", "Asia/Calcutta"].includes(Intl.DateTimeFormat().resolvedOptions().timeZone);
  } catch {
    return false;
  }
}

export function showsRupees(country) {
  return country ? country === "IN" : indianTimeZone();
}

export const priceLabel = (plan, rupees) => (rupees && plan.price_label_inr) || plan.price_label;
