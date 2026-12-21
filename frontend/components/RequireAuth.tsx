"use client";
import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { homeForRole, useAuth } from "@/lib/auth";
import { Spinner } from "./ui";

export function RequireAuth({ children, roles }: { children: React.ReactNode; roles?: string[] }) {
  const { user, loading } = useAuth();
  const router = useRouter();
  useEffect(() => {
    if (loading) return;
    if (!user) {
      const here = window.location.pathname + window.location.search;
      const next = here && here !== "/" && !here.startsWith("/login") ? `?next=${encodeURIComponent(here)}` : "";
      router.replace(`/login${next}`);
    } else if (roles && !roles.includes(user.role)) {
      // Send people to their own role's home (never loop on /app).
      router.replace(homeForRole(user.role));
    }
  }, [loading, user, router, roles]);
  if (loading) return <div className="flex justify-center p-10"><Spinner /></div>;
  if (!user) return null;
  if (roles && !roles.includes(user.role)) return null;
  return <>{children}</>;
}
