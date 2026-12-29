import Link from "next/link";
import { copy, pages } from "@/lib/copy";

export default function NotFound() {
  return (
    <div className="space-y-3">
      <h1>{pages.notFound}</h1>
      <p>{pages.notFoundNote}</p>
      <Link href="/" prefetch={false}>
        {copy.home}
      </Link>
    </div>
  );
}
