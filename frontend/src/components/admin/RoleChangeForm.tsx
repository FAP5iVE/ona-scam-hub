"use client";

import { type FormEvent, useEffect, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/Actions";
import { Alert } from "@/components/ui/Feedback";
import { FormField, Input, Select } from "@/components/ui/Fields";
import { apiRequest } from "@/lib/api/client";
import type { Role } from "@/lib/api/types";
import { adminCopy } from "@/lib/copy";
import { User } from "@/lib/schemas/auth";
import { Id } from "@/lib/schemas/common";
import { ChangeRole } from "@/lib/schemas/moderation";
import { AdminError, useAdminRetry } from "./AdminFeedback";

export function RoleChangeForm({ onChanged }: { onChanged: () => void }) {
  const cache = useQueryClient();
  const router = useRouter();
  const [accountId, setAccountId] = useState("");
  const [role, setRole] = useState("");
  const [idInvalid, setIdInvalid] = useState(false);
  const [roleInvalid, setRoleInvalid] = useState(false);
  const [inputInvalid, setInputInvalid] = useState(false);
  const [confirmation, setConfirmation] = useState<{
    id: string;
    role: Role;
  } | null>(null);
  const [pending, setPending] = useState(false);
  const [failure, setFailure] = useState<unknown>(null);
  const [changed, setChanged] = useState(false);
  const wait = useAdminRetry(failure);
  const errorSummary = useRef<HTMLDivElement>(null);
  const confirmButton = useRef<HTMLButtonElement>(null);
  const accountInput = useRef<HTMLInputElement>(null);
  const request = useRef<AbortController | null>(null);

  useEffect(() => () => request.current?.abort(), []);
  useEffect(() => {
    if (inputInvalid || failure) errorSummary.current?.focus();
  }, [inputInvalid, failure]);
  useEffect(() => {
    if (confirmation) confirmButton.current?.focus();
  }, [confirmation]);

  function review(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const id = Id.safeParse(accountId.trim());
    const parsed = ChangeRole.safeParse({ role });
    setIdInvalid(!id.success);
    setRoleInvalid(!parsed.success);
    setInputInvalid(!id.success || !parsed.success);
    setChanged(false);
    setFailure(null);
    if (id.success && parsed.success)
      setConfirmation({ id: id.data, role: parsed.data.role });
    else errorSummary.current?.focus();
  }

  async function change() {
    if (!confirmation || request.current || wait > 0) return;
    const controller = new AbortController();
    request.current = controller;
    setFailure(null);
    setPending(true);
    try {
      const next = await apiRequest(
        "/admin/users/" + confirmation.id + "/role",
        User,
        {
          method: "POST",
          body: { role: confirmation.role },
          signal: controller.signal,
        },
      );
      if (next.id !== confirmation.id || next.role !== confirmation.role)
        throw new Error("Role confirmation mismatch");
      if (controller.signal.aborted) return;
      await cache.cancelQueries();
      cache.clear();
      onChanged();
      router.refresh();
      setChanged(true);
      setConfirmation(null);
      setAccountId("");
      setRole("");
    } catch (error) {
      if (!controller.signal.aborted) setFailure(error);
    } finally {
      if (!controller.signal.aborted) {
        request.current = null;
        setPending(false);
      }
    }
  }

  return (
    <section className="grid gap-4 border-t border-border pt-4">
      <h2>{adminCopy.roleTitle}</h2>
      {changed && <Alert>{adminCopy.roleChanged}</Alert>}
      {confirmation ? (
        <div className="grid gap-3">
          <p className="font-semibold">{adminCopy.confirmTitle}</p>
          <p>
            {adminCopy.confirm(
              confirmation.id,
              adminCopy.roleOptions[confirmation.role],
            )}
          </p>
          {failure != null && (
            <AdminError failure={failure} wait={wait} ref={errorSummary} />
          )}
          <Button
            ref={confirmButton}
            pending={pending}
            disabled={wait > 0}
            onClick={() => void change()}
          >
            {adminCopy.confirmRole}
          </Button>
          <button
            type="button"
            disabled={pending}
            className="min-h-target justify-self-start text-link underline disabled:text-muted"
            onClick={() => {
              setConfirmation(null);
              setFailure(null);
              window.requestAnimationFrame(() => accountInput.current?.focus());
            }}
          >
            {adminCopy.cancelRole}
          </button>
        </div>
      ) : (
        <form className="grid gap-3" noValidate onSubmit={review}>
          {inputInvalid && (
            <Alert error ref={errorSummary}>
              {adminCopy.invalidFields}
            </Alert>
          )}
          <FormField
            id="role-account"
            label={adminCopy.userId}
            hint={adminCopy.userHint}
            error={idInvalid ? adminCopy.badId : undefined}
          >
            {(attributes) => (
              <Input
                {...attributes}
                ref={accountInput}
                required
                inputMode="numeric"
                autoComplete="off"
                value={accountId}
                onChange={(event) => {
                  setAccountId(event.target.value);
                  setIdInvalid(false);
                }}
                onBlur={() =>
                  setIdInvalid(!Id.safeParse(accountId.trim()).success)
                }
              />
            )}
          </FormField>
          <FormField
            id="role-select"
            label={adminCopy.role}
            error={roleInvalid ? adminCopy.badRole : undefined}
          >
            {(attributes) => (
              <Select
                {...attributes}
                required
                value={role}
                onChange={(event) => {
                  setRole(event.target.value);
                  setRoleInvalid(false);
                }}
                onBlur={() =>
                  setRoleInvalid(!ChangeRole.safeParse({ role }).success)
                }
              >
                <option value="">{adminCopy.chooseRole}</option>
                {Object.entries(adminCopy.roleOptions).map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </Select>
            )}
          </FormField>
          <Button type="submit">{adminCopy.reviewRole}</Button>
        </form>
      )}
    </section>
  );
}
