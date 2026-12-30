"use client";

import { useId, useRef, useState } from "react";
import { Button } from "@/components/ui/Actions";
import { Alert } from "@/components/ui/Feedback";
import { FormField, Input, Select } from "@/components/ui/Fields";
import type { IdentifierInput } from "@/lib/api/types";
import { lookup } from "@/lib/copy";
import { IdentifierType, NormalizedIdentifier } from "@/lib/schemas/identifier";

const keyboard = {
  phone: "tel",
  email: "email",
  social: "text",
  website: "url",
} as const;

type Props = {
  onCheck: (identifier: IdentifierInput) => void;
  onEdit?: () => void;
  pending?: boolean;
  blocked?: boolean;
};

export function LookupForm({
  onCheck,
  onEdit,
  pending = false,
  blocked = false,
}: Props) {
  const id = useId();
  const summary = useRef<HTMLDivElement>(null);
  const [type, setType] = useState<IdentifierInput["type"]>("phone");
  const [value, setValue] = useState("");
  const [validation, setValidation] = useState<"idle" | "blur" | "submit">(
    "idle",
  );
  const field = lookup[type];
  const invalid =
    validation !== "idle" &&
    !NormalizedIdentifier.safeParse({ type, value }).success;
  return (
    <form
      autoComplete="off"
      className="grid gap-4"
      noValidate
      onSubmit={(event) => {
        event.preventDefault();
        if (pending || blocked) return;
        const parsed = NormalizedIdentifier.safeParse({ type, value });
        if (parsed.success) {
          onCheck(parsed.data);
        } else {
          setValidation("submit");
          requestAnimationFrame(() => summary.current?.focus());
        }
      }}
    >
      {invalid && validation === "submit" && (
        <Alert error ref={summary}>
          {lookup.invalid}
        </Alert>
      )}
      <FormField id={id + "-type"} label={lookup.type}>
        {(attributes) => (
          <Select
            {...attributes}
            disabled={pending}
            value={type}
            onChange={(event) => {
              setType(IdentifierType.parse(event.target.value));
              setValidation("idle");
              onEdit?.();
            }}
          >
            {IdentifierType.options.map((kind) => (
              <option key={kind} value={kind}>
                {lookup[kind].label}
              </option>
            ))}
          </Select>
        )}
      </FormField>
      <FormField
        id={id}
        label={field.label}
        hint={field.hint}
        error={invalid ? field.error : undefined}
      >
        {(attributes) => (
          <Input
            {...attributes}
            value={value}
            disabled={pending}
            inputMode={keyboard[type]}
            autoCapitalize="none"
            spellCheck={false}
            onChange={(event) => {
              setValue(event.target.value);
              onEdit?.();
              if (validation === "submit") setValidation("blur");
            }}
            onBlur={() => {
              if (validation === "idle") setValidation("blur");
            }}
          />
        )}
      </FormField>
      <Button
        type="submit"
        disabled={blocked}
        pending={pending}
        onMouseDown={(event) => {
          // An error on blur can shift Check out from under the pointer before click.
          if (document.activeElement?.id === id) event.preventDefault();
        }}
      >
        {lookup.check}
      </Button>
    </form>
  );
}
