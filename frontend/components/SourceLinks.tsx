import { getSafeHref } from "@/lib/api";

export function SourceLinks({
  urls,
  sourceIndexMap,
}: {
  urls: string[];
  sourceIndexMap: Map<string, number>;
}) {
  if (!urls || urls.length === 0) return null;
  return (
    <span className="ml-1.5 inline-flex flex-wrap gap-1 align-middle">
      {urls.map((url) => {
        const idx = sourceIndexMap.get(url);
        let label = idx ? `[${idx}]` : "source";
        if (!idx) {
          try {
            label = new URL(url).hostname.replace(/^www\./, "");
          } catch {
            label = "source";
          }
        }
        return (
          <a
            key={url}
            href={getSafeHref(url)}
            target="_blank"
            rel="noopener noreferrer"
            title={url}
            className="rounded border border-slate-200 bg-slate-50 px-1.5 py-0.5 text-[11px] font-medium text-blue-700 hover:border-blue-300 hover:bg-blue-50"
          >
            {label}
          </a>
        );
      })}
    </span>
  );
}
