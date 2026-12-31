"use client";

import Link from "next/link";
import { type FormEvent, useRef, useState } from "react";
import { Button } from "@/components/ui/Actions";
import { Alert } from "@/components/ui/Feedback";
import { FormField, Input, Select } from "@/components/ui/Fields";
import { adminCopy, pages } from "@/lib/copy";
import { Id } from "@/lib/schemas/common";
import {
  ActorAuditResults,
  type ActorFilters,
  type AuditFilters,
  AuditQueryResults,
} from "./AuditResults";
import { useAdminSessionEnded } from "./adminSession";

const actions = Object.keys(
  adminCopy.actions,
) as (keyof typeof adminCopy.actions)[];
const targets = Object.keys(
  adminCopy.targets,
) as (keyof typeof adminCopy.targets)[];

export function AdminAudit() {
  const ended = useAdminSessionEnded();
  const [action, setAction] = useState("");
  const [target, setTarget] = useState("");
  const [actor, setActor] = useState("");
  const [invalid, setInvalid] = useState(false);
  const [applied, setApplied] = useState<AuditFilters | ActorFilters>({});
  const [revision, setRevision] = useState(0);
  const error = useRef<HTMLDivElement>(null);
  if (ended)
    return (
      <Link prefetch={false} href="/login?returnTo=%2Fadmin%2Faudit">
        {pages.login.title}
      </Link>
    );

  function apply(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const actorId = actor.trim() ? Id.safeParse(actor.trim()) : null;
    setInvalid(actorId !== null && !actorId.success);
    if (actorId && !actorId.success) {
      window.requestAnimationFrame(() => error.current?.focus());
      return;
    }
    const chosenAction = actions.find((value) => value === action);
    const chosenTarget = targets.find((value) => value === target);
    setApplied({
      ...(chosenAction ? { action: chosenAction } : {}),
      ...(chosenTarget ? { target_type: chosenTarget } : {}),
      ...(actorId?.success ? { actor_id: actorId.data } : {}),
    });
    setRevision((value) => value + 1);
  }

  return (
    <div className="grid min-w-0 gap-4">
      <Link prefetch={false} href="/admin">
        {adminCopy.summaryLink}
      </Link>
      <form className="grid gap-3" noValidate onSubmit={apply}>
        <h2>{adminCopy.filters}</h2>
        {invalid && (
          <Alert error ref={error}>
            {adminCopy.invalidFields}
          </Alert>
        )}
        <FormField id="audit-action" label={adminCopy.action}>
          {(attributes) => (
            <Select
              {...attributes}
              value={action}
              onChange={(event) => setAction(event.target.value)}
            >
              <option value="">{adminCopy.all}</option>
              {actions.map((value) => (
                <option key={value} value={value}>
                  {adminCopy.actions[value]}
                </option>
              ))}
            </Select>
          )}
        </FormField>
        <FormField id="audit-target" label={adminCopy.targetType}>
          {(attributes) => (
            <Select
              {...attributes}
              value={target}
              onChange={(event) => setTarget(event.target.value)}
            >
              <option value="">{adminCopy.all}</option>
              {targets.map((value) => (
                <option key={value} value={value}>
                  {adminCopy.targets[value]}
                </option>
              ))}
            </Select>
          )}
        </FormField>
        <FormField
          id="audit-actor"
          label={adminCopy.actor}
          hint={adminCopy.actorHint}
          error={invalid ? adminCopy.badId : undefined}
        >
          {(attributes) => (
            <Input
              {...attributes}
              value={actor}
              inputMode="numeric"
              autoComplete="off"
              onChange={(event) => {
                setActor(event.target.value);
                setInvalid(false);
              }}
              onBlur={() =>
                setInvalid(
                  actor.trim() !== "" && !Id.safeParse(actor.trim()).success,
                )
              }
            />
          )}
        </FormField>
        <Button type="submit">{adminCopy.apply}</Button>
        <button
          type="button"
          className="min-h-target justify-self-start text-link underline"
          onClick={() => {
            setAction("");
            setTarget("");
            setActor("");
            setInvalid(false);
            setApplied({});
            setRevision((value) => value + 1);
          }}
        >
          {adminCopy.clear}
        </button>
      </form>
      {"actor_id" in applied ? (
        <ActorAuditResults key={revision} filters={applied} />
      ) : (
        <AuditQueryResults key={revision} filters={applied} />
      )}
    </div>
  );
}
