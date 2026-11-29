// Helpers for the Google ID token ("credential") returned by Sign in with Google.
// The token is only decoded here to show the user's name and to drop expired
// tokens early; the Lambdas verify its signature and audience on every request.

export function decodeIdToken(token) {
  try {
    const base64 = token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
    const json = decodeURIComponent(
      atob(base64)
        .split("")
        .map((c) => "%" + ("00" + c.charCodeAt(0).toString(16)).slice(-2))
        .join("")
    );
    return JSON.parse(json);
  } catch (error) {
    return null;
  }
}

export function isExpired(claims) {
  return !claims || !claims.exp || claims.exp * 1000 <= Date.now();
}
