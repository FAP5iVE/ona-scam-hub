import Link from "next/link";
import { Skeleton, Spinner } from "@/components/ui/Feedback";
import { copy, pages } from "@/lib/copy";

export function FoundationPage({
  title,
  note,
}: {
  title: string;
  note: string;
}) {
  return (
    <div className="space-y-3">
      <h1>{title}</h1>
      <p>{note}</p>
      <p className="text-muted">{pages.unavailable}</p>
      <Link href="/" prefetch={false}>
        {copy.home}
      </Link>
    </div>
  );
}

export function PageLoading() {
  return (
    <div className="space-y-3" aria-busy="true">
      <Spinner />
      <Skeleton />
    </div>
  );
}

export function ReadingPage({
  content,
  draft = false,
}: {
  content: {
    title: string;
    sections: readonly { title: string; text: string }[];
  };
  draft?: boolean;
}) {
  return (
    <article className="space-y-5">
      <h1>{content.title}</h1>
      {draft && <p className="text-muted">{pages.draft}</p>}
      {content.sections.map(({ title, text }) => (
        <section className="space-y-2" key={title}>
          <h2>{title}</h2>
          <p>{text}</p>
        </section>
      ))}
    </article>
  );
}
