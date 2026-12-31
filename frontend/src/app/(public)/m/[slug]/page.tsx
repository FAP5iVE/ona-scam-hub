import type { Metadata } from "next";
import { headers } from "next/headers";
import Link from "next/link";
import { notFound } from "next/navigation";
import { cache, Suspense } from "react";
import { MerchantCard } from "@/components/merchant/MerchantCard";
import { ReviewList } from "@/components/review/ReviewList";
import { Alert, Skeleton, Spinner } from "@/components/ui/Feedback";
import { ApiError } from "@/lib/api/errors";
import { fetchApi, requestId } from "@/lib/api/server";
import { copy, merchantPublicCopy, pages } from "@/lib/copy";
import { Merchant, Slug } from "@/lib/schemas/merchant";
import { ReviewPage } from "@/lib/schemas/review";
import type { z } from "zod";

type Props = { params: Promise<{ slug: string }> };

async function publicRequest<T>(path: string, schema: z.ZodType<T>) {
  const incoming = await headers();
  const response = await fetchApi(path, {
    incoming,
    requestId: requestId(incoming),
  });
  const body: unknown = await response.json();
  if (!response.ok)
    throw ApiError.fromResponse(
      response.status,
      body,
      response.headers.get("Retry-After"),
    );
  return schema.parse(body);
}

const profileFor = cache(async (slug: string) => {
  if (slug === "me" || !Slug.safeParse(slug).success) notFound();
  try {
    const profile = await publicRequest("/merchants/" + slug, Merchant);
    return { profile };
  } catch (failure) {
    if (failure instanceof ApiError && failure.code === "not_found") notFound();
    return { failure };
  }
});

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug } = await params;
  const outcome = await profileFor(slug);
  if (!outcome.profile) return { title: copy.name, robots: { index: false } };
  const title = outcome.profile.name + " | " + copy.name;
  const description = merchantPublicCopy.metaDescription;
  return {
    title,
    description,
    alternates: { canonical: "/m/" + outcome.profile.slug },
    openGraph: {
      title,
      description,
      url: "/m/" + outcome.profile.slug,
      type: "website",
      siteName: copy.name,
    },
  };
}

export default async function MerchantPage({ params }: Props) {
  const { slug } = await params;
  const outcome = await profileFor(slug);
  if (!outcome.profile) {
    const failure = outcome.failure;
    const id =
      failure instanceof ApiError && /^[\w-]{1,64}$/.test(failure.requestId)
        ? failure.requestId
        : undefined;
    return (
      <section className="grid gap-3">
        <h1>{merchantPublicCopy.unavailable}</h1>
        <Alert error {...(id ? { requestId: id } : {})}>
          {copy.error}
        </Alert>
        <Link href={"/m/" + slug}>{pages.retry}</Link>
      </section>
    );
  }
  if (outcome.profile.slug !== slug) notFound();
  return (
    <div className="grid gap-4">
      <MerchantCard profile={outcome.profile} />
      <Suspense
        fallback={
          <div aria-busy="true">
            <Spinner />
            <Skeleton />
          </div>
        }
      >
        <ReviewSection slug={outcome.profile.slug} />
      </Suspense>
    </div>
  );
}

async function ReviewSection({ slug }: { slug: string }) {
  const first = await publicRequest(
    "/merchants/" + slug + "/reviews",
    ReviewPage,
  ).catch(() => undefined);
  return <ReviewList slug={slug} {...(first ? { initialPage: first } : {})} />;
}
