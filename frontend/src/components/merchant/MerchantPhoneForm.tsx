"use client";

import { type FormEvent, useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/Actions";
import { Alert } from "@/components/ui/Feedback";
import { FormField, Input } from "@/components/ui/Fields";
import { apiRequest } from "@/lib/api/client";
import type { MerchantSelf as Profile } from "@/lib/api/types";
import { ApiError } from "@/lib/api/errors";
import { authCopy, lookup, merchantCopy } from "@/lib/copy";
import { OtpVerify } from "@/lib/schemas/auth";
import { Accepted } from "@/lib/schemas/common";
import { NormalizedIdentifier } from "@/lib/schemas/identifier";
import { MerchantSelf } from "@/lib/schemas/merchant";
import { MerchantFailure, useMerchantRequest } from "./MerchantFeedback";

export function MerchantPhoneForm({
  onVerified,
}: {
  onVerified: (profile: Profile) => void;
}) {
  const [sent, setSent] = useState(false);
  const [phone, setPhone] = useState("");
  const [code, setCode] = useState("");
  const [invalid, setInvalid] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const request = useMerchantRequest();
  const summary = useRef<HTMLDivElement>(null);
  const phoneField = useRef<HTMLInputElement>(null);
  const codeField = useRef<HTMLInputElement>(null);
  const stepChanged = useRef(false);

  useEffect(() => {
    if (attempt) summary.current?.focus();
  }, [attempt]);
  useEffect(() => {
    if (request.failure) summary.current?.focus();
  }, [request.failure]);
  useEffect(() => {
    if (stepChanged.current) (sent ? codeField : phoneField).current?.focus();
    stepChanged.current = true;
  }, [sent]);

  function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const parsed = NormalizedIdentifier.safeParse({
      type: "phone",
      value: phone,
    });
    setAttempt((count) => (parsed.success ? 0 : count + 1));
    setInvalid(!parsed.success);
    if (!parsed.success) {
      request.clearFailure();
      return;
    }
    void request.run(
      (signal) =>
        apiRequest("/merchants/me/phone/otp/request", Accepted, {
          method: "POST",
          body: { phone: parsed.data.value },
          signal,
        }),
      () => {
        setPhone("");
        setCode("");
        setSent(true);
      },
    );
  }

  function verify(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const parsed = OtpVerify.safeParse({ code });
    setAttempt((count) => (parsed.success ? 0 : count + 1));
    setInvalid(!parsed.success);
    if (!parsed.success) {
      request.clearFailure();
      return;
    }
    void request.run(
      async (signal) => {
        const profile = await apiRequest(
          "/merchants/me/phone/otp/verify",
          MerchantSelf,
          {
            method: "POST",
            body: parsed.data,
            signal,
          },
        );
        if (profile.badge === "none")
          throw new Error("Phone verification incomplete");
        return profile;
      },
      (profile) => {
        setCode("");
        onVerified(profile);
      },
    );
  }
  const otpFailure =
    request.failure instanceof ApiError &&
    (request.failure.code === "otp_wrong" ||
      request.failure.code === "otp_expired" ||
      request.failure.code === "otp_locked")
      ? authCopy[request.failure.code]
      : undefined;
  const error = sent ? authCopy.codeInvalid : lookup.phone.error;
  return (
    <form noValidate onSubmit={sent ? verify : send} className="grid gap-3">
      {invalid && attempt > 0 && (
        <Alert error ref={summary}>
          {error}
        </Alert>
      )}
      {request.failure != null && (
        <MerchantFailure
          failure={request.failure}
          conflict={merchantCopy.phoneConflict}
          seconds={request.seconds}
          ref={summary}
        />
      )}
      {request.failure == null && request.seconds > 0 && (
        <p>{lookup.retryIn(request.seconds)}</p>
      )}
      {sent ? (
        <>
          <p role="status">{merchantCopy.codeSent}</p>
          <FormField
            id="merchant-code"
            label={authCopy.code}
            error={invalid ? error : otpFailure}
          >
            {(attributes) => (
              <Input
                {...attributes}
                ref={codeField}
                inputMode="numeric"
                maxLength={6}
                autoComplete="one-time-code"
                required
                value={code}
                disabled={request.pending}
                onBlur={() =>
                  setInvalid(!OtpVerify.safeParse({ code }).success)
                }
                onChange={(event) => {
                  setCode(event.target.value);
                  setInvalid(false);
                  setAttempt(0);
                  request.clearFailure();
                }}
              />
            )}
          </FormField>
          <Button
            type="submit"
            pending={request.pending}
            disabled={request.seconds > 0}
          >
            {merchantCopy.verifyCode}
          </Button>
          <button
            type="button"
            disabled={request.pending || request.seconds > 0}
            className="min-h-target justify-self-start text-link underline disabled:text-muted"
            onClick={() => {
              setSent(false);
              setCode("");
              setInvalid(false);
              setAttempt(0);
              request.clearFailure();
            }}
          >
            {merchantCopy.resendCode}
          </button>
        </>
      ) : (
        <>
          <FormField
            id="merchant-phone"
            label={authCopy.phone}
            hint={merchantCopy.phoneHint}
            error={invalid ? error : undefined}
          >
            {(attributes) => (
              <Input
                {...attributes}
                ref={phoneField}
                type="tel"
                required
                autoComplete="tel"
                value={phone}
                disabled={request.pending}
                onBlur={() =>
                  setInvalid(
                    !NormalizedIdentifier.safeParse({
                      type: "phone",
                      value: phone,
                    }).success,
                  )
                }
                onChange={(event) => {
                  setPhone(event.target.value);
                  setInvalid(false);
                  setAttempt(0);
                  request.clearFailure();
                }}
              />
            )}
          </FormField>
          <Button
            type="submit"
            pending={request.pending}
            disabled={request.seconds > 0}
          >
            {merchantCopy.sendCode}
          </Button>
        </>
      )}
    </form>
  );
}
