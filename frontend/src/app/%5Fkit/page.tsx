import { notFound } from "next/navigation";
import { Icon } from "@/components/icons/Icon";
import {
  Alert,
  Badge,
  Card,
  Skeleton,
  Spinner,
} from "@/components/ui/Feedback";
import { copy, kit } from "@/lib/copy";
import { FieldPreview } from "./FieldPreview";

export default function Kit() {
  if (process.env["APP_ENV"] !== "dev") notFound();
  return (
    <div className="grid gap-6">
      <div>
        <h1>{kit.title}</h1>
        <p className="mt-2">{kit.intro}</p>
      </div>
      <FieldPreview />
      <section className="grid gap-3">
        <h2>{kit.notices}</h2>
        <div className="flex flex-wrap gap-2">
          <Badge>{kit.unverified}</Badge>
          <Badge verified>{kit.verified}</Badge>
        </div>
        <Alert>{copy.caution}</Alert>
        <Alert error requestId={kit.request}>
          {copy.error}
        </Alert>
      </section>
      <section className="grid gap-3">
        <h2>{kit.waiting}</h2>
        <Card>
          <Spinner />
          <Skeleton />
          <p>{copy.cold}</p>
        </Card>
      </section>
      <section>
        <h2>{kit.icons}</h2>
        <ul className="mt-3 grid gap-3 sm:grid-cols-2">
          {(Object.keys(kit.symbols) as (keyof typeof kit.symbols)[]).map(
            (name) => (
              <li className="flex gap-2" key={name}>
                <Icon name={name} />
                {kit.symbols[name]}
              </li>
            ),
          )}
        </ul>
      </section>
    </div>
  );
}
