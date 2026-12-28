"use client";

import { useRouter } from "next/navigation";
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { Alert, Loading } from "@/components/ui";
import { api, ApiError, SESSION_EXPIRED, SESSION_RESTORED, token } from "@/lib/api";
import { belongsToThisTab, hosted, identity } from "./identity";
import { SECOND_FACTOR_REQUIRED } from "./secondFactor";
import type { Role, User } from "@/types/api";

export const HOME: Record<Role, string> = {
  student: "/student",
  organizer: "/organizer",
  evaluator: "/evaluator",
  admin: "/admin",
};

interface Auth {
  user: User | null;
  ready: boolean;
  /** The server ended the login while a page was open. The page stays until the user logs in again. */
  expired: boolean;
  login: (email: string, password: string) => Promise<void>;
  /** Logs in again on the open page. Another account opens its own start page. */
  resume: (email: string, password: string) => Promise<void>;
  logout: () => void;
  /** Ends the logins on all devices. Throws when the server cannot be reached, because then nothing has ended. */
  logoutEverywhere: () => Promise<void>;
  /** Loads the own account again, for example after the name was changed. */
  refresh: () => Promise<void>;
}

const AuthContext = createContext<Auth | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [ready, setReady] = useState(false);
  const [expired, setExpired] = useState(false);
  const router = useRouter();

  useEffect(() => {
    if (hosted) {
      const { data } = identity().auth.onAuthStateChange((event, session) => {
        if (!belongsToThisTab(session)) return;
        if (!session) {
          token.clear();
          setUser(null);
          setReady(true);
          return;
        }
        token.set(session.access_token);
        if (event === "PASSWORD_RECOVERY") window.location.replace("/login?reset=1");
        if (event === "INITIAL_SESSION" || event === "SIGNED_IN") {
          api.get<User>("/users/me").then(account => {
            if (token.get() === session.access_token) setUser(account);
          }).catch(() => setUser(null)).finally(() => setReady(true));
        }
      });
      return () => data.subscription.unsubscribe();
    }
    if (!token.get()) {
      setReady(true);
      return;
    }
    api.get<User>("/users/me").then(setUser).catch(() => undefined).finally(() => setReady(true));
  }, []);

  useEffect(() => {
    const onExpired = () => setExpired(true);
    window.addEventListener(SESSION_EXPIRED, onExpired);
    return () => window.removeEventListener(SESSION_EXPIRED, onExpired);
  }, []);

  async function signIn(email: string, password: string): Promise<User> {
    if (hosted) {
      const { data, error } = await identity().auth.signInWithPassword({ email, password });
      if (error) throw error;
      token.set(data.session.access_token);
      const account = await api.get<User>("/users/me");
      setExpired(false);
      setUser(account);
      return account;
    }
    const result = await api.post<{ access_token: string; user: User }>("/auth/login", { email, password });
    token.set(result.access_token);
    setExpired(false);
    setUser(result.user);
    return result.user;
  }

  async function login(email: string, password: string) {
    const signedIn = await signIn(email, password);
    router.replace(HOME[signedIn.role]);
  }

  async function resume(email: string, password: string) {
    const before = user;
    let signedIn: User;
    try {
      signedIn = await signIn(email, password);
    } catch (problem) {
      if (!(problem instanceof ApiError && problem.code === SECOND_FACTOR_REQUIRED)) throw problem;
      window.location.replace("/login"); // the login page asks for the code
      return;
    }
    if (before?.id === signedIn.id) window.dispatchEvent(new Event(SESSION_RESTORED));
    else router.replace(HOME[signedIn.role]);
  }

  async function refresh() {
    setUser(await api.get<User>("/users/me"));
  }

  function leave() {
    token.clear();
    setExpired(false);
    setUser(null);
    router.replace("/login");
  }

  function logout() {
    // The server ends the login too, so a copied token is useless. The page does not wait for it.
    if (token.get()) void api.post("/auth/logout", {}).catch(() => undefined);
    if (hosted) void identity().auth.signOut({ scope: "local" }).then(() => router.replace("/login"));
    leave();
  }

  async function logoutEverywhere() {
    await api.post("/auth/logout", { everywhere: true });
    if (hosted) await identity().auth.signOut({ scope: "global" });
    leave();
  }

  return (
    <AuthContext.Provider value={{ user, ready, expired, login, resume, logout, logoutEverywhere, refresh }}>{children}</AuthContext.Provider>
  );
}

export function useAuth(): Auth {
  const auth = useContext(AuthContext);
  if (!auth) throw new Error("useAuth must be used inside AuthProvider");
  return auth;
}

/** Only for a friendly page. The real permission check is always in the backend. */
export function RequireRole({ roles, children }: { roles: Role[]; children: ReactNode }) {
  const { user, ready } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (ready && !user) router.replace("/login");
  }, [ready, user, router]);

  if (!user) return <Loading />;
  if (!roles.includes(user.role)) return <Alert>Your role cannot open this page.</Alert>;
  return children;
}
