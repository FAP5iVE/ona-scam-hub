import { ModerationQueue } from "@/components/moderation/ModerationQueue";
import { pages } from "@/lib/copy";

export default function ModerationPage() {
  return (
    <section className="grid gap-4">
      <h1>{pages.moderation.title}</h1>
      <p>{pages.moderation.note}</p>
      <ModerationQueue />
    </section>
  );
}
