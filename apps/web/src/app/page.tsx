"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { RunStatus } from "@/components/run-status";
import { Button } from "@/components/ui/button";
import { api, type Run } from "@/lib/api";

export default function RunsPage() {
  const [runs, setRuns] = useState<Run[]>();
  const [error, setError] = useState("");

  useEffect(() => {
    const load = () =>
      api.runs().then(
        (answer) => {
          setRuns(answer.runs);
          setError("");
        },
        (problem: Error) => setError(problem.message),
      );
    load();
    const timer = setInterval(load, 3000);
    return () => clearInterval(timer);
  }, []);

  return (
    <>
      <div className="mb-6 flex items-center justify-between">
        <h1 className="text-2xl font-bold">Runs</h1>
        <Button asChild>
          <Link href="/runs/new">New run</Link>
        </Button>
      </div>
      {error && (
        <p role="alert" className="mb-4 text-destructive">
          {error}
        </p>
      )}
      {runs?.length === 0 && <p className="text-muted-foreground">No runs yet. Start one with a feature request.</p>}
      <ul className="divide-y">
        {runs?.map((run) => (
          <li key={run.run_id}>
            <Link href={`/runs/${run.run_id}`} className="block py-4 hover:bg-accent/40 sm:px-3">
              <span className="mb-2 block font-medium">{run.feature_request}</span>
              <RunStatus run={run} />
              <span className="mt-2 block text-sm break-all text-muted-foreground">
                {run.repo_path}, {new Date(run.created_at).toLocaleString()}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </>
  );
}
