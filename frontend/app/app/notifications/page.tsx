"use client";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { RequireAuth } from "@/components/RequireAuth";
import { Button, Card, PageHeader } from "@/components/ui";
import { api } from "@/lib/api";

export default function NotificationsPage() { return <RequireAuth><AppShell><Notifications /></AppShell></RequireAuth>; }

function Notifications() {
  const [items, setItems] = useState<any[]>([]);
  async function reload() { setItems(await api.notifications()); }
  useEffect(() => { reload(); }, []);
  return (
    <div>
      <PageHeader title="Notifications" subtitle="Access events, consent changes, emergency access." action={<Button variant="secondary" onClick={async () => { await api.markAllRead(); reload(); }}>Mark all read</Button>} />
      <div className="space-y-2">
        {items.map((n: any) => (
          <Card key={n.id} className={n.is_read ? "opacity-70" : ""}>
            <div className="flex items-start justify-between gap-2"><div><p className="font-medium">{n.title}</p><p className="text-sm text-slate-500">{n.body}</p><p className="mt-1 text-xs text-slate-400">{n.type} · {new Date(n.created_at).toLocaleString()}</p></div>
              {!n.is_read && <Button variant="ghost" onClick={async () => { await api.markRead(n.id); reload(); }}>Mark read</Button>}</div>
          </Card>
        ))}
        {!items.length && <Card><p className="text-sm text-slate-500">No notifications.</p></Card>}
      </div>
    </div>
  );
}
