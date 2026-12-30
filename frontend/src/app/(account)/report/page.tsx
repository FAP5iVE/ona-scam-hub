import { ReportForm } from "@/components/report/ReportForm";
import { pages } from "@/lib/copy";

export default function ReportPage() {
  return (
    <section className="grid gap-4">
      <h1>{pages.report.title}</h1>
      <p>{pages.report.note}</p>
      <ReportForm />
    </section>
  );
}
