import { copy } from "@/lib/copy";

export default function Home() {
  return (
    <>
      <h1 className="mb-3 text-title font-semibold leading-tight">
        {copy.heading}
      </h1>
      <p>{copy.caution}</p>
    </>
  );
}
