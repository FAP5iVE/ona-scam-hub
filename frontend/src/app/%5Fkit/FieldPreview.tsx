"use client";

import { useRef, useState } from "react";
import { z } from "zod";
import { Button, LoadMore } from "@/components/ui/Actions";
import { Alert } from "@/components/ui/Feedback";
import { FormField, Input, Select, Textarea } from "@/components/ui/Fields";
import { kit } from "@/lib/copy";

const modes = z.enum(["ready", "invalid", "disabled", "pending"]);
const required = z.string().trim().min(1);

export function FieldPreview() {
  const [mode, setMode] = useState<z.infer<typeof modes>>("ready");
  const [channel, setChannel] = useState("");
  const [subject, setSubject] = useState("");
  const [detail, setDetail] = useState("");
  const [touched, setTouched] = useState<Record<string, boolean>>({});
  const [checked, setChecked] = useState(false);
  const [end, setEnd] = useState(false);
  const summary = useRef<HTMLDivElement>(null);
  const disabled = mode === "disabled" || mode === "pending";
  function error(id: string, value: string) {
    return (mode === "invalid" || checked || touched[id]) &&
      !required.safeParse(value).success
      ? kit.required
      : undefined;
  }
  const invalid = Boolean(
    error("channel", channel) ||
    error("subject", subject) ||
    error("detail", detail),
  );

  return (
    <>
      <section className="grid gap-4">
        <h2>{kit.fields}</h2>
        <FormField id="state" label={kit.state}>
          {(attributes) => (
            <Select
              {...attributes}
              value={mode}
              onChange={(event) => {
                const choice = modes.safeParse(event.target.value);
                if (choice.success) {
                  setMode(choice.data);
                  setChecked(false);
                  setTouched({});
                  setEnd(false);
                  if (choice.data === "invalid") {
                    setChannel("");
                    setSubject("");
                    setDetail("");
                  }
                }
              }}
            >
              {modes.options.map((option) => (
                <option key={option} value={option}>
                  {kit.states[option]}
                </option>
              ))}
            </Select>
          )}
        </FormField>
        <form
          autoComplete="off"
          onBlur={(event) => {
            const id = event.target.id;
            if (id) setTouched((previous) => ({ ...previous, [id]: true }));
          }}
          className="grid gap-4 border-t border-rule pt-4"
          onSubmit={(event) => {
            event.preventDefault();
            setChecked(true);
            requestAnimationFrame(() => summary.current?.focus());
          }}
        >
          {checked && (
            <Alert ref={summary} error={invalid}>
              {invalid ? kit.invalid : kit.valid}
            </Alert>
          )}
          <FormField
            id="channel"
            label={kit.channel}
            error={error("channel", channel)}
          >
            {(attributes) => (
              <Select
                {...attributes}
                value={channel}
                disabled={disabled}
                onChange={(event) => setChannel(event.target.value)}
              >
                <option value="">{kit.choose}</option>
                <option>{kit.mobile}</option>
                <option>{kit.bank}</option>
              </Select>
            )}
          </FormField>
          <FormField
            id="subject"
            label={kit.subject}
            error={error("subject", subject)}
          >
            {(attributes) => (
              <Input
                {...attributes}
                value={subject}
                disabled={disabled}
                onChange={(event) => setSubject(event.target.value)}
              />
            )}
          </FormField>
          <FormField
            id="detail"
            label={kit.detail}
            hint={kit.hint}
            error={error("detail", detail)}
          >
            {(attributes) => (
              <Textarea
                {...attributes}
                value={detail}
                disabled={disabled}
                onChange={(event) => setDetail(event.target.value)}
              />
            )}
          </FormField>
          <Button
            type="submit"
            disabled={disabled}
            pending={mode === "pending"}
          >
            {kit.check}
          </Button>
        </form>
      </section>
      <section>
        <h2 className="mb-2">{kit.list}</h2>
        {mode === "disabled" ? (
          <p>{kit.empty}</p>
        ) : (
          <LoadMore
            state={mode === "pending" ? "loading" : end ? "end" : "ready"}
            onLoad={() => setEnd(true)}
          />
        )}
      </section>
    </>
  );
}
