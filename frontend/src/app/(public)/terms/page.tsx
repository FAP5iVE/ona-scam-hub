import { ReadingPage } from "@/components/layout/FoundationPage";
import { pages } from "@/lib/copy";

export default function Terms() {
  return <ReadingPage content={pages.terms} draft />;
}
