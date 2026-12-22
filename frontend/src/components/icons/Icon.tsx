const paths = {
  warning: "M12 3 2 21h20L12 3Zm0 7v4m0 3v.2",
  info: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM12 11v5m0-9v.2",
  clock: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM12 6v6l4 2",
  check: "m4 12 5 5L20 6",
  flag: "M5 21V4h8l1 2h6v9h-6l-1-2H5",
  search: "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0Zm-2 5 6 6",
  external: "M13 3h8v8m0-8L10 14m-1-9H4v15h15v-5",
  chevron: "m6 9 6 6 6-6",
};

export function Icon({ name }: { name: keyof typeof paths }) {
  return (
    <svg
      aria-hidden="true"
      className="size-6 shrink-0"
      viewBox="0 0 24 24"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      fill="none"
    >
      <path d={paths[name]} />
    </svg>
  );
}
