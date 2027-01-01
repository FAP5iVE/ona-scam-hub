import { ReadingPage } from "@/components/layout/FoundationPage";
import { pages } from "@/lib/copy";

export default function Privacy() {
  return (
    <div className="space-y-5">
      <ReadingPage content={pages.privacy} draft />
      <p>
        <a href="https://www.dpa.mw/lodge-a-complaint/">
          Complaints to Malawi’s Data Protection Authority
        </a>
      </p>
    </div>
  );
}
