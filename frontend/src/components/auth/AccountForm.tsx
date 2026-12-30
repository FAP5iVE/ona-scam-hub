"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { type FormEvent, useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/Actions";
import { FormField, Input } from "@/components/ui/Fields";
import { homeFor, returnPath } from "@/lib/auth/routes";
import { authCopy, pages } from "@/lib/copy";
import { SignIn, User } from "@/lib/schemas/auth";

export function AccountForm({
  mode,
  returnTo,
}: {
  mode: "login" | "register";
  returnTo?: string;
}) {
  const router = useRouter();
  const [error, setError] = useState(false);
  const [pending, setPending] = useState(false);
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const errorSummary = useRef<HTMLParagraphElement>(null);
  const register = mode === "register";
  const title = register ? pages.register.title : pages.login.title;

  useEffect(() => {
    if (error) errorSummary.current?.focus();
  }, [error]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const credentials = SignIn.safeParse({
      phone: phone.trim(),
      password,
    });
    if (pending) return;
    if (!credentials.success) {
      setError(true);
      return;
    }
    setPending(true);
    setError(false);
    try {
      const response = await fetch("/api/auth/" + mode, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(credentials.data),
        cache: "no-store",
        redirect: "error",
      });
      if (!response.ok) throw new Error("Session unavailable");
      const user = User.parse(await response.json());
      setPassword("");
      setPhone("");
      router.replace(
        user.phone_verified
          ? (returnPath(returnTo, user.role) ?? homeFor(user.role))
          : "/verify-phone",
      );
      router.refresh();
    } catch {
      setError(true);
    } finally {
      setPending(false);
    }
  }

  return (
    <section className="grid max-w-lg gap-4">
      <h1>{title}</h1>
      <p>{register ? pages.register.note : pages.login.note}</p>
      <form className="grid gap-4" onSubmit={submit}>
        <FormField id="account-phone" label={authCopy.phone}>
          {(attributes) => (
            <Input
              {...attributes}
              name="phone"
              type="tel"
              autoComplete="username"
              value={phone}
              onChange={(event) => setPhone(event.target.value)}
              required
            />
          )}
        </FormField>
        <FormField id="account-password" label={authCopy.password}>
          {(attributes) => (
            <Input
              {...attributes}
              name="password"
              type="password"
              autoComplete={register ? "new-password" : "current-password"}
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              required
            />
          )}
        </FormField>
        {error && (
          <p
            ref={errorSummary}
            role="alert"
            tabIndex={-1}
            className="text-risk"
          >
            {register ? authCopy.registerFailed : authCopy.loginFailed}
          </p>
        )}
        <Button type="submit" pending={pending} aria-label={title}>
          {title}
        </Button>
      </form>
      <Link
        className="text-link underline"
        href={register ? "/login" : "/register"}
      >
        {register ? pages.login.title : pages.register.title}
      </Link>
    </section>
  );
}
