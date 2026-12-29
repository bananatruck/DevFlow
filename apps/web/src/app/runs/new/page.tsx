"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { api } from "@/lib/api";

function Field({ id, label, hint, children }: { id: string; label: string; hint: string; children: React.ReactNode }) {
  return (
    <div className="space-y-2">
      <label htmlFor={id} className="text-sm font-medium">
        {label}
      </label>
      {children}
      <p id={`${id}-hint`} className="text-sm text-muted-foreground">
        {hint}
      </p>
    </div>
  );
}

export default function NewRunPage() {
  const router = useRouter();
  const [profile, setProfile] = useState("default");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function start(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const text = (name: string) => String(form.get(name) ?? "").trim();
    setBusy(true);
    setError("");
    try {
      const run = await api.start({
        feature_request: text("feature_request"),
        repo_path: text("repo_path"),
        base_branch: text("base_branch"),
        test_command: text("test_command"),
        model_profile: profile,
      });
      router.push(`/runs/${run.run_id}`);
    } catch (problem) {
      setError((problem as Error).message);
      setBusy(false);
    }
  }

  return (
    <form onSubmit={start} className="max-w-2xl space-y-6">
      <h1 className="text-2xl font-bold">New run</h1>
      <Field id="feature_request" label="What should change?" hint="One feature or fix, in plain words.">
        <Textarea id="feature_request" name="feature_request" rows={4} required aria-describedby="feature_request-hint" />
      </Field>
      <Field id="repo_path" label="Repository folder" hint="A git repository on this computer. Your checkout is not touched.">
        <Input id="repo_path" name="repo_path" placeholder="~/code/my-app" required aria-describedby="repo_path-hint" />
      </Field>
      <div className="grid gap-6 sm:grid-cols-2">
        <Field id="base_branch" label="Start from" hint="A branch. Empty means the one you are on.">
          <Input id="base_branch" name="base_branch" aria-describedby="base_branch-hint" />
        </Field>
        <Field id="test_command" label="Test command" hint="Empty means pytest, if there are Python tests.">
          <Input id="test_command" name="test_command" placeholder="npm test" aria-describedby="test_command-hint" />
        </Field>
      </div>
      <Field id="model_profile" label="Models" hint="The mix plans with the fast model and writes code with the strong one.">
        <Select value={profile} onValueChange={setProfile}>
          <SelectTrigger id="model_profile" className="w-full" aria-describedby="model_profile-hint">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="default">Mix of both</SelectItem>
            <SelectItem value="fast">Fast model only</SelectItem>
            <SelectItem value="quality">Strong model only</SelectItem>
          </SelectContent>
        </Select>
      </Field>
      <p className="text-sm text-muted-foreground">
        Parts of the repository are sent to the model provider. The code it writes is run by your tests, on this computer.
      </p>
      {error && (
        <p role="alert" className="text-destructive">
          {error}
        </p>
      )}
      <Button type="submit" disabled={busy}>
        {busy ? "Starting" : "Start run"}
      </Button>
    </form>
  );
}
