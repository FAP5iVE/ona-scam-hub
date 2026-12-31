"use client";

import { type FormEvent, useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/Actions";
import { Alert } from "@/components/ui/Feedback";
import { FormField, Input, Textarea } from "@/components/ui/Fields";
import { apiRequest } from "@/lib/api/client";
import { ApiError } from "@/lib/api/errors";
import type { MerchantSelf as Profile } from "@/lib/api/types";
import { lookup, merchantCopy } from "@/lib/copy";
import {
  MerchantSelf,
  MerchantCreate,
  MerchantUpdate,
} from "@/lib/schemas/merchant";
import { MerchantFailure, useMerchantRequest } from "./MerchantFeedback";

const fields = MerchantCreate.shape;
type Field = "name" | "slug" | "description";

export function ProfileForm({
  profile,
  onSaved,
}: {
  profile?: Profile;
  onSaved: (profile: Profile) => void;
}) {
  const [values, setValues] = useState({
    name: profile?.name ?? "",
    slug: profile?.slug ?? "",
    description: profile?.description ?? "",
  });
  const [errors, setErrors] = useState<Partial<Record<Field, boolean>>>({});
  const [attempt, setAttempt] = useState(0);
  const [saved, setSaved] = useState(false);
  const request = useMerchantRequest();
  const summary = useRef<HTMLDivElement>(null);
  const invalid = Object.values(errors).some(Boolean);
  useEffect(() => {
    if (attempt) summary.current?.focus();
  }, [attempt]);
  useEffect(() => {
    if (request.failure) summary.current?.focus();
  }, [request.failure]);

  function fieldError(field: Field) {
    return !fields[field].safeParse(values[field].trim()).success;
  }
  function change(field: Field, value: string) {
    setValues((prior) => ({ ...prior, [field]: value }));
    setErrors((prior) => ({ ...prior, [field]: false }));
    setSaved(false);
    setAttempt(0);
    request.clearFailure();
  }
  function blur(field: Field) {
    setErrors((prior) => ({ ...prior, [field]: fieldError(field) }));
  }
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const input = {
      name: values.name.trim(),
      slug: values.slug.trim(),
      description: values.description.trim(),
    };
    const errors = {
      name: fieldError("name"),
      slug: fieldError("slug"),
      description: fieldError("description"),
    };
    setErrors(errors);
    const invalidSubmit = Object.values(errors).some(Boolean);
    setAttempt((count) => (invalidSubmit ? count + 1 : 0));
    if (invalidSubmit) {
      request.clearFailure();
      return;
    }
    const body = (profile ? MerchantUpdate : MerchantCreate).safeParse(input);
    if (!body.success) return;
    void request.run(
      (signal) =>
        apiRequest(profile ? "/merchants/me" : "/merchants", MerchantSelf, {
          method: profile ? "PATCH" : "POST",
          body: body.data,
          signal,
        }),
      (next) => {
        setValues({
          name: next.name,
          slug: next.slug,
          description: next.description ?? "",
        });
        setSaved(true);
        onSaved(next);
      },
    );
  }

  const slugTaken =
    request.failure instanceof ApiError &&
    request.failure.code === "slug_taken";
  return (
    <form noValidate onSubmit={submit} className="grid gap-3">
      {invalid && attempt > 0 && (
        <Alert error ref={summary}>
          {merchantCopy.invalidFields}
        </Alert>
      )}
      {request.failure != null && (
        <MerchantFailure
          failure={request.failure}
          seconds={request.seconds}
          ref={summary}
        />
      )}
      {request.failure == null && request.seconds > 0 && (
        <p>{lookup.retryIn(request.seconds)}</p>
      )}
      {saved && <Alert>{merchantCopy.saved}</Alert>}
      <FormField
        id="merchant-name"
        label={merchantCopy.name}
        error={errors.name ? merchantCopy.nameError : undefined}
      >
        {(attributes) => (
          <Input
            {...attributes}
            required
            maxLength={120}
            value={values.name}
            onBlur={() => blur("name")}
            onChange={(event) => change("name", event.target.value)}
            disabled={request.pending}
          />
        )}
      </FormField>
      <FormField
        id="merchant-slug"
        label={merchantCopy.slug}
        hint={merchantCopy.slugHint}
        error={
          slugTaken
            ? merchantCopy.slugTaken
            : errors.slug
              ? merchantCopy.slugError
              : undefined
        }
      >
        {(attributes) => (
          <Input
            {...attributes}
            required
            maxLength={48}
            value={values.slug}
            autoCapitalize="none"
            autoCorrect="off"
            onBlur={() => blur("slug")}
            onChange={(event) => change("slug", event.target.value)}
            disabled={request.pending}
          />
        )}
      </FormField>
      <FormField
        id="merchant-description"
        label={merchantCopy.description}
        hint={merchantCopy.descriptionHint}
        error={errors.description ? merchantCopy.descriptionError : undefined}
      >
        {(attributes) => (
          <Textarea
            {...attributes}
            maxLength={500}
            value={values.description}
            onBlur={() => blur("description")}
            onChange={(event) => change("description", event.target.value)}
            disabled={request.pending}
          />
        )}
      </FormField>
      <Button
        type="submit"
        pending={request.pending}
        disabled={request.seconds > 0}
      >
        {profile ? merchantCopy.save : merchantCopy.create}
      </Button>
    </form>
  );
}
