"use client";

import { use, useEffect, useState } from "react";
import { RunStatus } from "@/components/run-status";
import { Button } from "@/components/ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { api, isOver, type Artifacts, type Run } from "@/lib/api";

const STEPS = ["planning", "checklist", "executing", "validating", "summarizing"] as const;
const STEP_NAMES = ["Plan", "Checklist", "Execute", "Validate", "Summary"];
const TABS = { summary: "Summary", diff: "Patch", test_log: "Tests", plan: "Plan", checklist: "Checklist" } as const;

function Steps({ status }: { status: Run["status"] }) {
  const shown = status === "repairing" ? "validating" : status;
  const now = status === "completed" ? STEPS.length : STEPS.findIndex((step) => step === shown);
  return (
    <ol className="flex flex-wrap gap-x-6 gap-y-2 text-sm">
      {STEP_NAMES.map((name, index) => (
        <li
          key={name}
          aria-current={index === now ? "step" : undefined}
          className={index < now ? "text-green-400" : index === now ? "font-semibold" : "text-muted-foreground"}
        >
          {index < now ? "✓ " : `${index + 1}. `}
          {name}
          {index === now && status === "repairing" && ", repairing"}
        </li>
      ))}
    </ol>
  );
}

function lineLook(line: string) {
  if (/^(\+\+\+|---|diff |index |new file|deleted file)/.test(line)) return "text-muted-foreground";
  if (line.startsWith("+")) return "bg-green-500/10 text-green-400";
  if (line.startsWith("-")) return "bg-red-500/10 text-red-400";
  return line.startsWith("@@") ? "text-blue-400" : "";
}

function Text({ kind, content }: { kind: keyof typeof TABS; content: string | null }) {
  if (!content) return <p className="text-muted-foreground">Nothing here.</p>;
  if (kind !== "diff") return <pre className="overflow-x-auto text-sm whitespace-pre-wrap">{content}</pre>;
  return (
    <pre className="overflow-x-auto text-sm">
      {content.split("\n").map((line, index) => (
        <span key={index} className={`block px-2 ${lineLook(line)}`}>
          {line || " "}
        </span>
      ))}
    </pre>
  );
}

export default function RunPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [run, setRun] = useState<Run>();
  const [artifacts, setArtifacts] = useState<Artifacts>();
  const [error, setError] = useState("");

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>;
    let left = false;
    async function follow() {
      try {
        const latest = await api.run(id);
        const made = latest.status === "completed" ? await api.artifacts(id) : undefined;
        if (left) return;
        setRun(latest);
        setArtifacts(made);
        setError("");
        if (isOver(latest.status)) return;
      } catch (problem) {
        if (left) return;
        setError((problem as Error).message);
      }
      timer = setTimeout(follow, 1000);
    }
    follow();
    return () => {
      left = true;
      clearTimeout(timer);
    };
  }, [id]);

  const problem = error && (
    <p role="alert" className="text-destructive">
      {error}
    </p>
  );
  if (!run) return problem || <p className="text-muted-foreground">Loading</p>;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-2">
          <h1 className="text-2xl font-bold">{run.feature_request}</h1>
          <RunStatus run={run} />
          <p className="text-sm break-all text-muted-foreground">{run.repo_path}</p>
        </div>
        {!isOver(run.status) && (
          <Button variant="outline" onClick={() => api.cancel(id).catch((e: Error) => setError(e.message))}>
            Cancel run
          </Button>
        )}
      </div>
      {!["failed", "cancelled"].includes(run.status) && <Steps status={run.status} />}
      {problem}
      {run.message && (
        <p role="alert" className="text-destructive">
          {run.message}
        </p>
      )}
      {run.status === "cancelled" && <p>Cancelled. The repository is as it was.</p>}
      {run.branch && (
        <p>
          Branch <code className="rounded bg-muted px-1.5 py-0.5 text-sm break-all">{run.branch}</code>
        </p>
      )}
      {artifacts && (
        <Tabs defaultValue="summary">
          <TabsList className="h-auto flex-wrap">
            {Object.entries(TABS).map(([kind, name]) => (
              <TabsTrigger key={kind} value={kind}>
                {name}
              </TabsTrigger>
            ))}
          </TabsList>
          {(Object.keys(TABS) as (keyof typeof TABS)[]).map((kind) => (
            <TabsContent key={kind} value={kind} className="rounded-lg border bg-card p-4">
              <Text kind={kind} content={artifacts[kind]} />
            </TabsContent>
          ))}
        </Tabs>
      )}
    </div>
  );
}
