// Поиск региона Яндекса или Google по названию (бесплатно, с кэшем на сервере).
import { LoaderCircle, Plus } from "lucide-react";
import { useEffect, useState } from "react";

import { describeError } from "@/api/client";
import { REGION_QUERY_MIN_LENGTH, useRegionSearch } from "@/api/jsonseo";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ENGINE_TITLES } from "@/lib/labels";
import type { RegionOut, SearchEngine } from "@/types/api";

/** Пауза после ввода перед поиском, мс: не запрашиваем на каждую букву. */
const SEARCH_DELAY_MS = 400;
/** Сколько найденных регионов показывать. */
const MAX_RESULTS = 8;

interface RegionSearchProps {
  engine: SearchEngine;
  /** Выбран регион. */
  onSelect: (region: RegionOut) => void;
}

export function RegionSearch({ engine, onSelect }: RegionSearchProps) {
  const [text, setText] = useState("");
  const [query, setQuery] = useState("");

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setQuery(text);
    }, SEARCH_DELAY_MS);
    return () => {
      window.clearTimeout(timer);
    };
  }, [text]);

  const search = useRegionSearch(engine, query);
  const tooShort = query.trim().length < REGION_QUERY_MIN_LENGTH;

  return (
    <div className="grid gap-2">
      <div className="relative">
        <Input
          value={text}
          placeholder={`Регион ${ENGINE_TITLES[engine]}: город, область, страна`}
          aria-label={`Поиск региона ${ENGINE_TITLES[engine]}`}
          onChange={(event) => {
            setText(event.target.value);
          }}
        />
        {search.isFetching && (
          <LoaderCircle className="absolute top-2.5 right-2.5 size-4 animate-spin text-muted-foreground" />
        )}
      </div>
      {search.isError && <p className="text-sm text-destructive">{describeError(search.error)}</p>}
      {!tooShort && search.data && search.data.regions.length === 0 && (
        <p className="text-sm text-muted-foreground">Ничего не найдено</p>
      )}
      {!tooShort && search.data && search.data.regions.length > 0 && (
        <ul className="grid gap-1">
          {search.data.regions.slice(0, MAX_RESULTS).map((region) => (
            <li key={region.id}>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                className="h-auto w-full justify-start py-1.5 text-left whitespace-normal"
                onClick={() => {
                  onSelect(region);
                  setText("");
                  setQuery("");
                }}
              >
                <Plus />
                <span>
                  {region.name}
                  {region.description && (
                    <span className="text-muted-foreground"> — {region.description}</span>
                  )}
                  <span className="text-muted-foreground"> ({region.id})</span>
                </span>
              </Button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
