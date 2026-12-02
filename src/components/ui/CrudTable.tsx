"use client";

import { useCallback, useEffect, useState } from "react";
import { Loader, Pencil, Plus, Search, Trash, X } from "lucide-react";
import { Badge, ErrorBanner, ProgressBar } from "@/components/ui";
import { ApiError, apiFetch, Paginated } from "@/lib/api";

export type Row = { id: number | string } & Record<string, unknown>;

export type Column = {
  key: string;
  label: string;
  type?: "text" | "badge" | "progress";
};

export type SelectOption = string | { value: string | number; label: string };

export type Field = {
  key: string;
  label: string;
  type?: "text" | "email" | "number" | "select" | "textarea";
  options?: SelectOption[];
  /** For select fields with numeric foreign keys (e.g. school, subject). */
  valueType?: "number" | "string";
  allowEmpty?: boolean;
  emptyLabel?: string;
  required?: boolean;
  defaultValue?: string | number;
};

type CrudTableProps<T extends Row> = {
  entity: string;
  /** Django REST API endpoint, e.g. "/students/" */
  endpoint: string;
  columns: Column[];
  fields: Field[];
  /** Extra buttons in the toolbar next to "Add". */
  toolbarActions?: React.ReactNode;
  /** Extra action buttons per row before Edit/Delete. */
  rowActions?: (row: T, reload: () => void) => React.ReactNode;
  /** Increment to force a reload from outside. */
  refreshKey?: number;
  /** Hide the Add button (e.g. when a custom upload modal is used). */
  hideAdd?: boolean;
  /** Hide the Edit button. */
  hideEdit?: boolean;
};

function optionValue(opt: SelectOption): string {
  return typeof opt === "string" ? opt : String(opt.value);
}

function optionLabel(opt: SelectOption): string {
  return typeof opt === "string" ? opt : opt.label;
}

export function CrudTable<T extends Row>({
  entity,
  endpoint,
  columns,
  fields,
  toolbarActions,
  rowActions,
  refreshKey = 0,
  hideAdd = false,
  hideEdit = false,
}: CrudTableProps<T>) {
  const [rows, setRows] = useState<T[]>([]);
  const [totalCount, setTotalCount] = useState(0);
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [editing, setEditing] = useState<T | null>(null);
  const [formOpen, setFormOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const sep = endpoint.includes("?") ? "&" : "?";
      const path = query.trim()
        ? `${endpoint}${sep}search=${encodeURIComponent(query.trim())}`
        : endpoint;
      const data = await apiFetch<Paginated<T> | T[]>(path);
      if (Array.isArray(data)) {
        setRows(data);
        setTotalCount(data.length);
      } else {
        setRows(data.results);
        setTotalCount(data.count);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load data.");
    } finally {
      setLoading(false);
    }
  }, [endpoint, query]);

  useEffect(() => {
    const timer = setTimeout(load, query ? 250 : 0);
    return () => clearTimeout(timer);
  }, [load, refreshKey, query]);

  function openAdd() {
    setEditing(null);
    setFormError(null);
    setFormOpen(true);
  }

  function openEdit(row: T) {
    setEditing(row);
    setFormError(null);
    setFormOpen(true);
  }

  async function handleDelete(id: number | string) {
    if (!confirm(`Delete this ${entity.toLowerCase()}?`)) return;
    try {
      await apiFetch(`${endpoint}${id}/`, { method: "DELETE" });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete.");
    }
  }

  async function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setSaving(true);
    setFormError(null);

    const form = new FormData(e.currentTarget);
    const payload: Record<string, unknown> = {};
    for (const f of fields) {
      const raw = String(form.get(f.key) ?? "").trim();
      if (raw === "" && f.allowEmpty) {
        payload[f.key] = null;
      } else if (f.type === "number" || (f.type === "select" && f.valueType === "number")) {
        payload[f.key] = raw === "" ? null : Number(raw);
      } else {
        payload[f.key] = raw;
      }
    }

    try {
      if (editing) {
        await apiFetch(`${endpoint}${editing.id}/`, {
          method: "PATCH",
          body: JSON.stringify(payload),
        });
      } else {
        await apiFetch(endpoint, {
          method: "POST",
          body: JSON.stringify(payload),
        });
      }
      setFormOpen(false);
      await load();
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Failed to save.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div>
      {error && <ErrorBanner message={error} onRetry={load} />}

      <div className="rounded-2xl border border-slate-200 bg-white shadow-sm">
        {/* Toolbar */}
        <div className="flex flex-col gap-3 border-b border-slate-200 p-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="relative w-full sm:max-w-xs">
            <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-slate-400" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={`Search ${entity.toLowerCase()}s...`}
              className="h-9 w-full rounded-lg border border-slate-200 bg-slate-50 pr-3 pl-9 text-sm outline-none focus:border-brand-blue focus:bg-white focus:ring-2 focus:ring-brand-blue/20"
            />
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {toolbarActions}
            {!hideAdd && (
              <button
                onClick={openAdd}
                className="inline-flex h-9 items-center justify-center gap-1.5 rounded-lg bg-brand-blue px-3.5 text-sm font-medium text-white shadow-sm hover:bg-blue-700"
              >
                <Plus className="size-4" /> Add {entity}
              </button>
            )}
          </div>
        </div>

        {/* Table */}
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs text-slate-500 uppercase">
              <tr>
                {columns.map((c) => (
                  <th key={c.key} className="px-4 py-3 font-medium whitespace-nowrap">
                    {c.label}
                  </th>
                ))}
                <th className="px-4 py-3 text-right font-medium">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading && rows.length === 0 ? (
                <tr>
                  <td colSpan={columns.length + 1} className="px-4 py-10 text-center text-slate-500">
                    <span className="inline-flex items-center gap-2">
                      <Loader className="size-4 animate-spin" /> Loading {entity.toLowerCase()}s...
                    </span>
                  </td>
                </tr>
              ) : (
                rows.map((row) => (
                  <tr key={String(row.id)} className="hover:bg-slate-50/60">
                    {columns.map((c) => (
                      <td key={c.key} className="px-4 py-3 whitespace-nowrap text-slate-700">
                        <Cell column={c} value={row[c.key]} />
                      </td>
                    ))}
                    <td className="px-4 py-3 text-right whitespace-nowrap">
                      {rowActions?.(row, load)}
                      {!hideEdit && (
                        <button
                          onClick={() => openEdit(row)}
                          className="rounded-md p-1.5 text-slate-500 hover:bg-brand-blue/10 hover:text-brand-blue"
                          aria-label="Edit"
                        >
                          <Pencil className="size-4" />
                        </button>
                      )}
                      <button
                        onClick={() => handleDelete(row.id)}
                        className="rounded-md p-1.5 text-slate-500 hover:bg-rose-50 hover:text-rose-600"
                        aria-label="Delete"
                      >
                        <Trash className="size-4" />
                      </button>
                    </td>
                  </tr>
                ))
              )}
              {!loading && rows.length === 0 && (
                <tr>
                  <td colSpan={columns.length + 1} className="px-4 py-10 text-center text-slate-500">
                    No {entity.toLowerCase()}s found.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>

        <div className="border-t border-slate-200 px-4 py-3 text-xs text-slate-500">
          Showing {rows.length} of {totalCount}
        </div>
      </div>

      {/* Add / Edit modal */}
      {formOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
          <form
            key={String(editing?.id ?? "new")}
            onSubmit={handleSubmit}
            className="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-2xl bg-white shadow-xl"
          >
            <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
              <h3 className="font-semibold text-slate-900">
                {editing ? `Edit ${entity}` : `Add ${entity}`}
              </h3>
              <button
                type="button"
                onClick={() => setFormOpen(false)}
                className="rounded-md p-1 text-slate-500 hover:bg-slate-100"
                aria-label="Close"
              >
                <X className="size-5" />
              </button>
            </div>

            {formError && (
              <div className="mx-5 mt-4 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
                {formError}
              </div>
            )}

            <div className="grid gap-4 p-5 sm:grid-cols-2">
              {fields.map((f) => {
                const rawVal = editing?.[f.key] ?? f.defaultValue ?? "";
                const defaultVal =
                  rawVal === null || rawVal === undefined ? "" : String(rawVal);

                return (
                  <label
                    key={f.key}
                    className={`text-sm ${f.type === "textarea" ? "sm:col-span-2" : ""}`}
                  >
                    <span className="mb-1.5 block font-medium text-slate-700">{f.label}</span>
                    {f.type === "select" ? (
                      <select
                        name={f.key}
                        required={f.required ?? !f.allowEmpty}
                        defaultValue={
                          defaultVal ||
                          (f.allowEmpty
                            ? ""
                            : f.options?.[0]
                              ? optionValue(f.options[0])
                              : "")
                        }
                        className="h-10 w-full rounded-lg border border-slate-200 bg-white px-3 outline-none focus:border-brand-blue focus:ring-2 focus:ring-brand-blue/20"
                      >
                        {f.allowEmpty && <option value="">{f.emptyLabel ?? "— None —"}</option>}
                        {f.options?.map((o) => (
                          <option key={optionValue(o)} value={optionValue(o)}>
                            {optionLabel(o)}
                          </option>
                        ))}
                      </select>
                    ) : f.type === "textarea" ? (
                      <textarea
                        name={f.key}
                        rows={3}
                        required={f.required ?? false}
                        defaultValue={defaultVal}
                        className="w-full rounded-lg border border-slate-200 p-3 outline-none focus:border-brand-blue focus:ring-2 focus:ring-brand-blue/20"
                      />
                    ) : (
                      <input
                        name={f.key}
                        type={f.type ?? "text"}
                        required={f.required ?? true}
                        defaultValue={defaultVal}
                        className="h-10 w-full rounded-lg border border-slate-200 px-3 outline-none focus:border-brand-blue focus:ring-2 focus:ring-brand-blue/20"
                      />
                    )}
                  </label>
                );
              })}
            </div>

            <div className="flex justify-end gap-2 border-t border-slate-200 px-5 py-4">
              <button
                type="button"
                onClick={() => setFormOpen(false)}
                className="h-9 rounded-lg border border-slate-200 px-4 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={saving}
                className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-brand-blue px-4 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-60"
              >
                {saving && <Loader className="size-4 animate-spin" />}
                {editing ? "Save changes" : `Add ${entity}`}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}

function Cell({ column, value }: { column: Column; value: unknown }) {
  if (value === undefined || value === null || value === "") {
    return <span className="text-slate-400">—</span>;
  }
  if (column.type === "badge") return <Badge value={String(value)} />;
  if (column.type === "progress") {
    const num = Number(value);
    return (
      <div className="flex w-32 items-center gap-2">
        <ProgressBar value={num} />
        <span className="w-9 text-xs text-slate-500">{num}%</span>
      </div>
    );
  }
  return <>{String(value)}</>;
}
