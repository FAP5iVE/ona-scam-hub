import { copy } from "@/lib/copy";
export default function Home() {
  return (
    <>
      <h1 className="mb-3">{copy.heading}</h1>
      <p id="advice" tabIndex={-1}>
        {copy.caution}
      </p>
    </>
  );
}
