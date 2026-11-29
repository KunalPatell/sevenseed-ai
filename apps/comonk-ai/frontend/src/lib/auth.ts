export interface ComonkUser {
  name: string;
  email: string;
  is_verified: number;
  target_role?: string;
  contacts_used?: number;
}

const TOKEN_KEY = "comonk_token";
/** Stored instead of a Comonk token when the user is signed in with their
 * Sevenseed account. The hub's login cookie authenticates every request. */
export const SEVENSEED_SESSION = "sevenseed-session";
const USER_KEY = "comonk_user";

export const Auth = {
  save(token: string, user: ComonkUser) {
    localStorage.setItem(TOKEN_KEY, token);
    localStorage.setItem(USER_KEY, JSON.stringify(user));
  },
  clear() {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
  },
  token(): string | null {
    if (typeof window === "undefined") return null;
    return localStorage.getItem(TOKEN_KEY);
  },
  user(): ComonkUser | null {
    if (typeof window === "undefined") return null;
    const raw = localStorage.getItem(USER_KEY);
    if (!raw) return null;
    try {
      return JSON.parse(raw) as ComonkUser;
    } catch {
      return null;
    }
  },
  isLoggedIn(): boolean {
    return !!this.token();
  },
  isSevenseedSession(): boolean {
    return this.token() === SEVENSEED_SESSION;
  },
  /** Pick up a Sevenseed login (cookie) when there's no Comonk token. */
  async syncSevenseed(): Promise<ComonkUser | null> {
    if (typeof window === "undefined") return null;
    const tok = this.token();
    if (tok && tok !== SEVENSEED_SESSION) return this.user();
    try {
      const res = await fetch("/comonk-ai/api/auth/me", { credentials: "same-origin" });
      if (!res.ok) {
        if (tok === SEVENSEED_SESSION) this.clear();
        return null;
      }
      const me = await res.json();
      const user: ComonkUser = { name: me.name, email: me.email, is_verified: me.is_verified,
        target_role: me.target_role, contacts_used: me.contacts_used };
      this.save(SEVENSEED_SESSION, user);
      return user;
    } catch {
      return tok === SEVENSEED_SESSION ? this.user() : null;
    }
  },
};
