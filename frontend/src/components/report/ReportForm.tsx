"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useRef, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/Actions";
import { Alert } from "@/components/ui/Feedback";
import { FormField, Input, Select, Textarea } from "@/components/ui/Fields";
import { apiRequest } from "@/lib/api/client";
import { ApiError } from "@/lib/api/errors";
import { copy, lookup, pages, publicCopy, reportCopy } from "@/lib/copy";
import { queryKeys } from "@/lib/query/keys";
import { BrandList, TagList } from "@/lib/schemas/common";
import { IdentifierType, NormalizedIdentifier } from "@/lib/schemas/identifier";
import { Report, ReportCreate, ReportChannel } from "@/lib/schemas/report";
import { ChannelSelect } from "./ChannelSelect";
import { TagPicker } from "./TagPicker";

type Fields = "identifier" | "tags" | "channel" | "brand" | "description";
const messages: Record<Fields, string> = {
  identifier: reportCopy.invalidIdentifier,
  tags: reportCopy.invalidTags,
  channel: reportCopy.invalidChannel,
  brand: reportCopy.invalidBrand,
  description: reportCopy.tooLong,
};
const scamTags = TagList.refine(({ items }) =>
  items.every((tag) => tag.kind === "scam"),
);

export function ReportForm() {
  const cache = useQueryClient();
  const tags = useQuery({
    queryKey: queryKeys.tags("scam"),
    queryFn: ({ signal }) =>
      apiRequest("/tags?kind=scam", scamTags, { signal }),
  });
  const brands = useQuery({
    queryKey: queryKeys.brands,
    queryFn: ({ signal }) => apiRequest("/brands", BrandList, { signal }),
  });
  const [kind, setKind] = useState<"phone" | "email" | "social" | "website">(
    "phone",
  );
  const [input, setInput] = useState("");
  const [selected, setSelected] = useState<string[]>([]);
  const [channel, setChannel] = useState("");
  const [brand, setBrand] = useState("");
  const [description, setDescription] = useState("");
  const [errors, setErrors] = useState<Fields[]>([]);
  const [serverError, setServerError] = useState("");
  const [pending, setPending] = useState(false);
  const [sent, setSent] = useState(false);
  const inFlight = useRef(false);
  const summary = useRef<HTMLDivElement>(null);
  const count = Array.from(description).length;
  const fieldError = (field: Fields) =>
    errors.includes(field) ? messages[field] : undefined;

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (inFlight.current) return;
    const identifier = NormalizedIdentifier.safeParse({
      type: kind,
      value: input,
    });
    const invalid: Fields[] = [];
    if (!identifier.success) invalid.push("identifier");
    if (
      !selected.length ||
      selected.some((id) => !tags.data?.items.some((tag) => tag.id === id))
    )
      invalid.push("tags");
    if (!ReportChannel.safeParse(channel).success) invalid.push("channel");
    if (brand && !brands.data?.items.some((item) => item.id === brand))
      invalid.push("brand");
    if (count > 1000) invalid.push("description");
    setErrors(invalid);
    setServerError("");
    if (invalid.length || !identifier.success) {
      requestAnimationFrame(() => summary.current?.focus());
      return;
    }
    const payload = ReportCreate.parse({
      identifier: identifier.data,
      tag_ids: selected,
      channel,
      ...(brand ? { brand_id: brand } : {}),
      ...(description.trim() ? { description: description.trim() } : {}),
    });
    inFlight.current = true;
    setPending(true);
    try {
      await apiRequest("/reports", Report, { method: "POST", body: payload });
      setSent(true);
      setInput("");
      setSelected([]);
      setChannel("");
      setBrand("");
      setDescription("");
      void cache.invalidateQueries({ queryKey: queryKeys.reportsMine });
    } catch (error) {
      const key = error instanceof ApiError ? error.code : "";
      setServerError(
        Object.hasOwn(reportCopy.errors, key)
          ? reportCopy.errors[key as keyof typeof reportCopy.errors]
          : copy.error,
      );
      requestAnimationFrame(() => summary.current?.focus());
    } finally {
      inFlight.current = false;
      setPending(false);
    }
  }

  if (sent)
    return (
      <div className="grid gap-4">
        <p role="status">{publicCopy.report_success}</p>
        <Button onClick={() => setSent(false)}>{reportCopy.sendAnother}</Button>
      </div>
    );
  if (tags.isPending || brands.isPending)
    return <p role="status">{reportCopy.loading}</p>;
  if (tags.isError || brands.isError || !tags.data.items.length)
    return (
      <div className="grid gap-4">
        <Alert error>{reportCopy.loadFailed}</Alert>
        <Button
          onClick={() => {
            void tags.refetch();
            void brands.refetch();
          }}
        >
          {pages.retry}
        </Button>
      </div>
    );
  return (
    <form className="grid max-w-lg gap-4" noValidate onSubmit={submit}>
      <div tabIndex={-1} ref={summary}>
        {errors.length > 0 && (
          <Alert error>
            {errors.map((field) => messages[field]).join(" ")}
          </Alert>
        )}
        {serverError && <Alert error>{serverError}</Alert>}
      </div>
      <FormField id="report-type" label={reportCopy.identifierType}>
        {(attributes) => (
          <Select
            {...attributes}
            value={kind}
            onChange={(event) =>
              setKind(IdentifierType.parse(event.target.value))
            }
          >
            {IdentifierType.options.map((type) => (
              <option key={type} value={type}>
                {lookup[type].label}
              </option>
            ))}
          </Select>
        )}
      </FormField>
      <FormField
        id="report-value"
        label={reportCopy.identifier}
        error={fieldError("identifier")}
      >
        {(attributes) => (
          <Input
            {...attributes}
            value={input}
            onChange={(event) => setInput(event.target.value)}
          />
        )}
      </FormField>
      <TagPicker
        tags={tags.data.items}
        selected={selected}
        onChange={setSelected}
        {...(fieldError("tags") ? { error: messages.tags } : {})}
      />
      <ChannelSelect
        value={channel}
        onChange={setChannel}
        error={fieldError("channel")}
      />
      <FormField
        id="report-brand"
        label={reportCopy.brand}
        error={fieldError("brand")}
      >
        {(attributes) => (
          <Select
            {...attributes}
            value={brand}
            onChange={(event) => setBrand(event.target.value)}
          >
            <option value="">{reportCopy.noBrand}</option>
            {brands.data.items.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </Select>
        )}
      </FormField>
      <FormField
        id="report-description"
        label={reportCopy.description}
        hint={reportCopy.descriptionHint}
        error={fieldError("description")}
      >
        {(attributes) => (
          <Textarea
            {...attributes}
            value={description}
            onChange={(event) => setDescription(event.target.value)}
          />
        )}
      </FormField>
      <p className="text-secondary text-muted">{reportCopy.count(count)}</p>
      <Button type="submit" pending={pending}>
        {reportCopy.submit}
      </Button>
    </form>
  );
}
