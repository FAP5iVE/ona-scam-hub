import { AdminDashboard } from "@/components/admin/AdminDashboard";
import { pages } from "@/lib/copy";

export default function AdminPage() {
  return (
    <section className="grid gap-4">
      <h1>{pages.admin.title}</h1>
      <AdminDashboard />
    </section>
  );
}
