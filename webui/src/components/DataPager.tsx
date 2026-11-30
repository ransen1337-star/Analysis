import { ChevronLeft, ChevronRight } from "lucide-react";
import { useApp } from "../app/context";
import { Button, Choice } from "./ui";
export function DataPager({
  page,
  pageSize,
  total,
  onPage,
  onSize,
  busy = false,
}: {
  page: number;
  pageSize: number;
  total: number;
  onPage: (page: number) => void;
  onSize: (size: number) => void;
  busy?: boolean;
}) {
  const { t } = useApp();
  const pages = Math.max(1, Math.ceil(total / pageSize));
  const numbers = [
    ...new Set([
      1,
      ...Array.from({ length: 3 }, (_, i) => page - 1 + i),
      pages,
    ]),
  ]
    .filter((n) => n >= 1 && n <= pages)
    .sort((a, b) => a - b);
  return (
    <div className="data-pagination">
      <span>
        {t("总计", "Total")} <strong>{total.toLocaleString()}</strong>
      </span>
      <div className="pager-controls">
        <Choice
          label={t("每页条数", "Rows per page")}
          value={String(pageSize)}
          onChange={(v) => onSize(Number(v))}
          options={[
            ["20", "20"],
            ["50", "50"],
            ["100", "100"],
          ]}
        />
        <Button
          variant="tertiary"
          isIconOnly
          aria-label={t("上一页", "Previous page")}
          isDisabled={busy || page <= 1}
          onPress={() => onPage(page - 1)}
        >
          <ChevronLeft size={16} />
        </Button>
        {numbers.map((number, i) => (
          <span className="page-number" key={number}>
            {i > 0 && number - numbers[i - 1] > 1 && (
              <span className="page-ellipsis">…</span>
            )}
            <Button
              size="sm"
              variant={number === page ? "primary" : "tertiary"}
              aria-label={t(`第 ${number} 页`, `Page ${number}`)}
              aria-current={number === page ? "page" : undefined}
              isDisabled={busy}
              onPress={() => onPage(number)}
            >
              {number}
            </Button>
          </span>
        ))}
        <Button
          variant="tertiary"
          isIconOnly
          aria-label={t("下一页", "Next page")}
          isDisabled={busy || page >= pages}
          onPress={() => onPage(page + 1)}
        >
          <ChevronRight size={16} />
        </Button>
      </div>
    </div>
  );
}
