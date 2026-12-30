import { headers } from "next/headers";
import { FeedError } from "@/components/feed/FeedError";
import { FlagFeed } from "@/components/feed/FlagFeed";
import { FeedResponse } from "@/components/feed/schema";
import { ApiError } from "@/lib/api/errors";
import { fetchApi, requestId } from "@/lib/api/server";
import { pages } from "@/lib/copy";

async function firstPage() {
  const incoming = await headers();
  const id = requestId(incoming);
  try {
    const response = await fetchApi("/feed/recent-flags", {
      incoming,
      requestId: id,
    });
    const body: unknown = await response.json();
    if (!response.ok) {
      throw ApiError.fromResponse(
        response.status,
        body,
        response.headers.get("Retry-After"),
      );
    }
    return { page: FeedResponse.parse(body) };
  } catch (failure) {
    const upstream = failure instanceof ApiError ? failure : undefined;
    return {
      id:
        upstream && /^[\w-]{1,64}$/.test(upstream.requestId)
          ? upstream.requestId
          : id,
      code: upstream?.code,
    };
  }
}

export default async function FeedPage() {
  const initial = await firstPage();
  return (
    <div className="space-y-4">
      <h1>{pages.feed.title}</h1>
      {"page" in initial && initial.page ? (
        <FlagFeed initialPage={initial.page} />
      ) : (
        <>
          <FeedError code={initial.code} requestId={initial.id} />
          <a href="/feed">{pages.retry}</a>
        </>
      )}
    </div>
  );
}
