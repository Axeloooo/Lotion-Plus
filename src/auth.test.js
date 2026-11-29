import { decodeIdToken, isExpired } from "./auth";

const encode = (obj) =>
  btoa(unescape(encodeURIComponent(JSON.stringify(obj)))) // UTF-8, like a real JWT.replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");

test("decodeIdToken reads the payload of a JWT", () => {
  const token = `${encode({ alg: "RS256" })}.${encode({
    name: "Zoë",
    email: "a@example.com",
  })}.sig`;
  expect(decodeIdToken(token)).toEqual({ name: "Zoë", email: "a@example.com" });
});

test("decodeIdToken returns null for garbage", () => {
  expect(decodeIdToken("not-a-jwt")).toBeNull();
});

test("isExpired", () => {
  const now = Math.floor(Date.now() / 1000);
  expect(isExpired({ exp: now + 60 })).toBe(false);
  expect(isExpired({ exp: now - 60 })).toBe(true);
  expect(isExpired(null)).toBe(true);
});
