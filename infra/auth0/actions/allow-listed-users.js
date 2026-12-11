/**
 * 許した人だけがログインできるようにする（Auth0 の post-login の Action。infra/auth0/login.tf）。
 * 許す人のメールアドレスは秘密 ALLOWED_EMAILS（カンマ区切り）に入れる。
 */
exports.onExecutePostLogin = async (event, api) => {
  const allowed = (event.secrets.ALLOWED_EMAILS || "")
    .split(",")
    .map((email) => email.trim().toLowerCase())
    .filter(Boolean);
  const email = (event.user.email || "").toLowerCase();
  if (!event.user.email_verified || !allowed.includes(email)) {
    api.access.deny("このアカウントでは Textbook Creator を使えません");
  }
};
