// Only verify.py supplies these short-lived SQLite fixture accounts.
export async function fillAccount(page, role) {
  const account = JSON.parse(process.env.TEST_ACCOUNTS)[role.toLowerCase()];
  await page.fill("#identifier", account.email);
  await page.fill("#password", account.password);
}
