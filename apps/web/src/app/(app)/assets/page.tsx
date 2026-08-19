"use client";

import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { assetsApi } from "@/lib/endpoints/assets";
import { PageShell } from "@/components/page-shell";
import { Card, CardContent, Input } from "@/components/ui/base";
import { Search, ChevronRight, ChevronDown, Box } from "lucide-react";
import type { AssetNode } from "@/types";

function TreeNode({ node, allNodes, depth }: { node: AssetNode; allNodes: AssetNode[]; depth: number }) {
  const [open, setOpen] = useState(depth < 1);
  const children = allNodes.filter((n) => n.parent_id === node.id);
  const hasChildren = children.length > 0;

  return (
    <div>
      <div
        className="flex cursor-pointer items-center gap-2 rounded-lg px-2 py-1.5 hover:bg-gray-50"
        style={{ paddingLeft: `${depth * 20 + 8}px` }}
        onClick={() => hasChildren && setOpen((o) => !o)}
      >
        {hasChildren ? (
          open ? <ChevronDown className="h-4 w-4 text-gray-400" /> : <ChevronRight className="h-4 w-4 text-gray-400" />
        ) : (
          <Box className="h-4 w-4 text-gray-300" />
        )}
        <span className="text-sm text-gray-900">{node.name}</span>
        <span className="text-xs text-gray-400">{node.code}</span>
        <span className="ml-auto rounded-full bg-gray-100 px-2 py-0.5 text-[10px] uppercase text-gray-500">
          {node.level}
        </span>
      </div>
      {open && children.map((child) => <TreeNode key={child.id} node={child} allNodes={allNodes} depth={depth + 1} />)}
    </div>
  );
}

export default function AssetsPage() {
  const [query, setQuery] = useState("");

  const { data: tree, isLoading } = useQuery({
    queryKey: ["assets", "tree", "all"],
    queryFn: () => assetsApi.tree().then((r) => r.data),
  });

  const { data: searchResults } = useQuery({
    queryKey: ["assets", "search", query],
    enabled: query.length >= 2,
    queryFn: () => assetsApi.search(query).then((r) => r.data),
  });

  const roots = useMemo(() => (tree ?? []).filter((n) => n.parent_id === null), [tree]);
  const showSearch = query.length >= 2;

  return (
    <PageShell title="Equipment Tree">
      <div className="mb-4 max-w-md">
        <div className="relative">
          <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-400" />
          <Input
            placeholder="Cari nama atau kode aset…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            className="pl-9"
          />
        </div>
      </div>

      <Card>
        <CardContent>
          {isLoading ? (
            <div className="text-sm text-gray-500">Memuat equipment tree…</div>
          ) : showSearch ? (
            <div className="space-y-1">
              {searchResults?.length ? (
                searchResults.map((n) => (
                  <div key={n.id} className="flex items-center gap-2 rounded-lg px-2 py-1.5 hover:bg-gray-50">
                    <Box className="h-4 w-4 text-gray-300" />
                    <span className="text-sm text-gray-900">{n.name}</span>
                    <span className="text-xs text-gray-400">{n.code}</span>
                    <span className="ml-auto text-xs text-gray-400">{n.path.replaceAll(".", " / ")}</span>
                  </div>
                ))
              ) : (
                <div className="text-sm text-gray-500">Tidak ada hasil untuk &quot;{query}&quot;.</div>
              )}
            </div>
          ) : roots.length === 0 ? (
            <div className="text-sm text-gray-500">Belum ada equipment tree untuk plant ini.</div>
          ) : (
            roots.map((root) => <TreeNode key={root.id} node={root} allNodes={tree ?? []} depth={0} />)
          )}
        </CardContent>
      </Card>
    </PageShell>
  );
}
