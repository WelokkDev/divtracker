/** The server refuses an activity dated after this, today in UTC. */
export const latestDate = () => new Date().toISOString().slice(0, 10);

/** Today on this device, so an evening entry is not dated tomorrow, and never past `latestDate`. */
export function today(): string {
  const local = new Date().toLocaleDateString("en-CA");
  const latest = latestDate();
  return local.localeCompare(latest) < 0 ? local : latest;
}
