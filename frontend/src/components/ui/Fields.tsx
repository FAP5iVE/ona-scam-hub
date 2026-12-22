import type { ComponentProps, ReactNode } from "react";
import { Icon } from "@/components/icons/Icon";

export function Input(props: ComponentProps<"input">) {
  return <input {...props} className="field" />;
}
export function Select(props: ComponentProps<"select">) {
  return <select {...props} className="field" />;
}
export function Textarea(props: ComponentProps<"textarea">) {
  return <textarea rows={3} {...props} className="field block" />;
}

type FieldProps = {
  id: string;
  label: string;
  hint?: string;
  error?: string | undefined;
  children: (attributes: {
    id: string;
    "aria-describedby": string | undefined;
    "aria-invalid": boolean;
  }) => ReactNode;
};

export function FormField({ id, label, hint, error, children }: FieldProps) {
  const description = [hint && id + "-hint", error && id + "-error"]
    .filter(Boolean)
    .join(" ");
  return (
    <div className="grid gap-1">
      <label htmlFor={id} className="font-semibold">
        {label}
      </label>
      {hint && (
        <p id={id + "-hint"} className="text-secondary text-muted">
          {hint}
        </p>
      )}
      {children({
        id,
        "aria-describedby": description || undefined,
        "aria-invalid": Boolean(error),
      })}
      {error && (
        <p id={id + "-error"} className="flex gap-2 text-risk">
          <Icon name="warning" />
          {error}
        </p>
      )}
    </div>
  );
}
