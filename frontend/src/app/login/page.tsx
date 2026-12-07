import type { Metadata } from "next";
import { LoginForm } from "./LoginForm";

export const metadata: Metadata = { title: "Log in" };

export default function LoginPage() {
  return (
    <main className="mx-auto grid max-w-md gap-4 px-4 py-16">
      <div className="grid gap-1">
        <h1 className="text-3xl font-bold tracking-tight">Log in to book</h1>
        <p className="text-sm text-muted">Patients, staff and doctors sign in here. Demo only; all data is synthetic.</p>
      </div>
      <LoginForm />
    </main>
  );
}
