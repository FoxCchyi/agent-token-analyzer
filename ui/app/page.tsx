"use client";

import { ChangeEvent, startTransition, useState } from "react";

type SpanRecord = {
  id: string;
  parent_id: string | null;
  type: string;
  started_at: string;
  ended_at: string | null;
  duration_ms: number | null;
  status: string;
  error_data: unknown;
  input_data: unknown;
  output_data: unknown;
  prompt_tokens: number;
  completion_tokens: number;
  cost_usd: number;
  breakdown: Record<string, unknown>;
};

type TreeNode = {
  span: SpanRecord;
  children: TreeNode[];
};

export default function Page() {
  const [fileName, setFileName] = useState("No file selected");
  const [spans, setSpans] = useState<SpanRecord[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [collapsedIds, setCollapsedIds] = useState<Set<string>>(new Set());

  const tree = buildTree(spans);
  const selectedSpan = spans.find((span) => span.id === selectedId) ?? null;
  const totalPrompt = spans.reduce((sum, span) => sum + span.prompt_tokens, 0);
  const totalCompletion = spans.reduce(
    (sum, span) => sum + span.completion_tokens,
    0,
  );
  const totalCost = spans.reduce((sum, span) => sum + span.cost_usd, 0);

  function handleFileChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) {
      return;
    }

    setFileName(file.name);
    setErrorMessage(null);

    file
      .text()
      .then((text) => {
        const parsed = JSON.parse(text);
        if (!Array.isArray(parsed)) {
          throw new Error("Trace file must be a JSON array.");
        }

        const nextSpans = parsed.map(assertSpanRecord);
        startTransition(() => {
          setSpans(nextSpans);
          setSelectedId(nextSpans[0]?.id ?? null);
          setCollapsedIds(new Set());
        });
      })
      .catch((error: unknown) => {
        const message =
          error instanceof Error ? error.message : "Failed to read the file.";
        startTransition(() => {
          setSpans([]);
          setSelectedId(null);
          setErrorMessage(message);
        });
      });
  }

  return (
    <main className="shell">
      <section className="hero">
        <p className="eyebrow">Trace UI</p>
        <h1>Agent Trace Viewer</h1>
        <p className="lede">
          Load a <code>trace_output.json</code> file, inspect the span tree, and
          click any node to review full token, timing, input, and error details.
        </p>
        <label className="uploadCard">
          <span className="uploadLabel">Choose Trace JSON</span>
          <span className="uploadHint">{fileName}</span>
          <input
            aria-label="Choose a trace JSON file"
            className="hiddenInput"
            type="file"
            accept="application/json"
            onChange={handleFileChange}
          />
        </label>
        <div className="actionRow">
          <button className="ghostButton" onClick={handleLoadDemo} type="button">
            Load Demo Trace
          </button>
          <button className="ghostButton" onClick={expandAll} type="button">
            Expand All
          </button>
          <button className="ghostButton" onClick={collapseAll} type="button">
            Collapse All
          </button>
        </div>
        {errorMessage ? <p className="errorText">{errorMessage}</p> : null}
      </section>

      <section className="summaryGrid">
        <SummaryCard label="Spans" value={String(spans.length)} />
        <SummaryCard label="Prompt Tokens" value={String(totalPrompt)} />
        <SummaryCard label="Completion Tokens" value={String(totalCompletion)} />
        <SummaryCard label="Cost (USD)" value={totalCost.toFixed(6)} />
      </section>

      <section className="workspace">
        <div className="panel treePanel">
          <div className="panelHeader">
            <h2>Span Tree</h2>
            <span>{spans.length ? `${spans.length} loaded` : "Waiting for file"}</span>
          </div>
          {tree.length ? (
            <div className="treeRoot">
              {tree.map((node) => (
                <TreeBranch
                  key={node.span.id}
                  node={node}
                  selectedId={selectedId}
                  onSelect={setSelectedId}
                  collapsedIds={collapsedIds}
                  onToggle={toggleCollapse}
                  depth={0}
                />
              ))}
            </div>
          ) : (
            <EmptyState text="Load a trace file to build the tree view." />
          )}
        </div>

        <div className="panel detailPanel">
          <div className="panelHeader">
            <h2>Node Detail</h2>
            <span>
              {selectedSpan ? shortId(selectedSpan.id) : "No node selected"}
            </span>
          </div>
          {selectedSpan ? (
            <div className="detailBody">
              <div className="detailGrid">
                <DetailRow label="Type" value={selectedSpan.type} />
                <DetailRow label="Status" value={selectedSpan.status} />
                <DetailRow
                  label="Duration"
                  value={
                    selectedSpan.duration_ms === null
                      ? "-"
                      : `${selectedSpan.duration_ms} ms`
                  }
                />
                <DetailRow label="Prompt" value={String(selectedSpan.prompt_tokens)} />
                <DetailRow
                  label="Completion"
                  value={String(selectedSpan.completion_tokens)}
                />
                <DetailRow
                  label="Cost"
                  value={`$${selectedSpan.cost_usd.toFixed(6)}`}
                />
                <DetailRow label="Started" value={selectedSpan.started_at} />
                <DetailRow label="Ended" value={selectedSpan.ended_at ?? "-"} />
                <DetailRow
                  label="Parent"
                  value={selectedSpan.parent_id ? shortId(selectedSpan.parent_id) : "root"}
                />
              </div>

              <JsonBlock label="Input Data" value={selectedSpan.input_data} />
              <JsonBlock label="Output Data" value={selectedSpan.output_data} />
              <JsonBlock label="Breakdown" value={selectedSpan.breakdown} />
              <JsonBlock label="Error Data" value={selectedSpan.error_data} />
            </div>
          ) : (
            <EmptyState text="Select a node in the tree to inspect its payload." />
          )}
        </div>
      </section>
    </main>
  );

  function handleLoadDemo() {
    setFileName("sample-trace.json");
    setErrorMessage(null);

    fetch("/sample-trace.json")
      .then((response) => {
        if (!response.ok) {
          throw new Error("Failed to load bundled demo trace.");
        }
        return response.json();
      })
      .then((parsed: unknown) => {
        if (!Array.isArray(parsed)) {
          throw new Error("Bundled demo trace is not a JSON array.");
        }

        const nextSpans = parsed.map(assertSpanRecord);
        startTransition(() => {
          setSpans(nextSpans);
          setSelectedId(nextSpans[0]?.id ?? null);
          setCollapsedIds(new Set());
        });
      })
      .catch((error: unknown) => {
        const message =
          error instanceof Error ? error.message : "Failed to load the demo trace.";
        startTransition(() => {
          setSpans([]);
          setSelectedId(null);
          setErrorMessage(message);
        });
      });
  }

  function toggleCollapse(id: string) {
    startTransition(() => {
      setCollapsedIds((current) => {
        const next = new Set(current);
        if (next.has(id)) {
          next.delete(id);
        } else {
          next.add(id);
        }
        return next;
      });
    });
  }

  function expandAll() {
    startTransition(() => {
      setCollapsedIds(new Set());
    });
  }

  function collapseAll() {
    startTransition(() => {
      setCollapsedIds(new Set(spans.map((span) => span.id)));
    });
  }
}

type SummaryCardProps = {
  label: string;
  value: string;
};

function SummaryCard({ label, value }: SummaryCardProps) {
  return (
    <div className="summaryCard">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

type TreeBranchProps = {
  node: TreeNode;
  selectedId: string | null;
  onSelect: (id: string) => void;
  collapsedIds: Set<string>;
  onToggle: (id: string) => void;
  depth: number;
};

function TreeBranch({
  node,
  selectedId,
  onSelect,
  collapsedIds,
  onToggle,
  depth,
}: TreeBranchProps) {
  const isSelected = node.span.id === selectedId;
  const childCount = node.children.length;
  const isCollapsed = collapsedIds.has(node.span.id);

  return (
    <div className="branch">
      <div
        className={isSelected ? "treeNode selected" : "treeNode"}
        style={{ marginLeft: `${depth * 16}px` }}
      >
        <div className="nodeRow">
          {childCount ? (
            <button
              aria-label={isCollapsed ? "Expand node" : "Collapse node"}
              className="toggleButton"
              onClick={() => onToggle(node.span.id)}
              type="button"
            >
              {isCollapsed ? "+" : "-"}
            </button>
          ) : (
            <span className="toggleSpacer" />
          )}
          <button
            className="nodeMainButton"
            onClick={() => onSelect(node.span.id)}
            type="button"
          >
            <span className="nodeTitle">
              {node.span.type}
              {node.span.input_data &&
              typeof node.span.input_data === "object" &&
              node.span.input_data !== null &&
              "tool_name" in (node.span.input_data as Record<string, unknown>)
                ? `:${String((node.span.input_data as Record<string, unknown>).tool_name)}`
                : ""}
            </span>
            <span
              className={
                node.span.status === "error" ? "nodeStatus error" : "nodeStatus"
              }
            >
              {node.span.status}
            </span>
            <span className="nodeMeta">
              {shortId(node.span.id)}
              {childCount
                ? ` • ${childCount} child${childCount > 1 ? "ren" : ""}`
                : ""}
            </span>
          </button>
        </div>
      </div>
      {!isCollapsed
        ? node.children.map((child) => (
            <TreeBranch
              key={child.span.id}
              node={child}
              selectedId={selectedId}
              onSelect={onSelect}
              collapsedIds={collapsedIds}
              onToggle={onToggle}
              depth={depth + 1}
            />
          ))
        : null}
    </div>
  );
}

type DetailRowProps = {
  label: string;
  value: string;
};

function DetailRow({ label, value }: DetailRowProps) {
  return (
    <div className="detailRow">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

type JsonBlockProps = {
  label: string;
  value: unknown;
};

function JsonBlock({ label, value }: JsonBlockProps) {
  return (
    <section className="jsonBlock">
      <h3>{label}</h3>
      <pre>{formatJson(value)}</pre>
    </section>
  );
}

type EmptyStateProps = {
  text: string;
};

function EmptyState({ text }: EmptyStateProps) {
  return <div className="emptyState">{text}</div>;
}

function buildTree(spans: SpanRecord[]): TreeNode[] {
  const nodes = new Map<string, TreeNode>();
  const roots: TreeNode[] = [];

  for (const span of spans) {
    nodes.set(span.id, { span, children: [] });
  }

  for (const span of spans) {
    const node = nodes.get(span.id);
    if (!node) {
      continue;
    }
    if (!span.parent_id) {
      roots.push(node);
      continue;
    }
    const parent = nodes.get(span.parent_id);
    if (parent) {
      parent.children.push(node);
    } else {
      roots.push(node);
    }
  }

  return roots;
}

function shortId(value: string): string {
  return value.slice(0, 8);
}

function formatJson(value: unknown): string {
  if (value === null || value === undefined) {
    return "null";
  }
  try {
    return JSON.stringify(value, null, 2);
  } catch {
    return String(value);
  }
}

function assertSpanRecord(value: unknown): SpanRecord {
  if (!value || typeof value !== "object") {
    throw new Error("Each span must be a JSON object.");
  }

  const record = value as Partial<SpanRecord>;
  if (typeof record.id !== "string" || typeof record.type !== "string") {
    throw new Error("Each span must include string id and type fields.");
  }

  return {
    id: record.id,
    parent_id:
      typeof record.parent_id === "string" || record.parent_id === null
        ? record.parent_id
        : null,
    type: record.type,
    started_at: typeof record.started_at === "string" ? record.started_at : "",
    ended_at:
      typeof record.ended_at === "string" || record.ended_at === null
        ? record.ended_at
        : null,
    duration_ms:
      typeof record.duration_ms === "number" || record.duration_ms === null
        ? record.duration_ms
        : null,
    status: typeof record.status === "string" ? record.status : "unknown",
    error_data: record.error_data ?? null,
    input_data: record.input_data ?? null,
    output_data: record.output_data ?? null,
    prompt_tokens:
      typeof record.prompt_tokens === "number" ? record.prompt_tokens : 0,
    completion_tokens:
      typeof record.completion_tokens === "number" ? record.completion_tokens : 0,
    cost_usd: typeof record.cost_usd === "number" ? record.cost_usd : 0,
    breakdown:
      record.breakdown && typeof record.breakdown === "object"
        ? (record.breakdown as Record<string, unknown>)
        : {},
  };
}
