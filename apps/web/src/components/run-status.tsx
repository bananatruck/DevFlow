import { Badge } from "@/components/ui/badge";
import type { Run } from "@/lib/api";

const LOOKS: Partial<Record<Run["status"], string>> = {
  completed: "border-green-500/30 text-green-400",
  failed: "border-red-500/30 text-red-400",
  cancelled: "text-muted-foreground",
};

const TESTS = { passed: "tests passed", failed: "tests failed", none: "no tests run" };

export function RunStatus({ run }: { run: Run }) {
  return (
    <span className="flex flex-wrap gap-2">
      <Badge variant="outline" className={LOOKS[run.status] ?? "border-blue-500/30 text-blue-400"}>
        {run.status}
      </Badge>
      {run.tests && (
        <Badge
          variant="outline"
          className={
            run.tests === "passed" ? LOOKS.completed : run.tests === "failed" ? LOOKS.failed : LOOKS.cancelled
          }
        >
          {TESTS[run.tests]}
        </Badge>
      )}
    </span>
  );
}
