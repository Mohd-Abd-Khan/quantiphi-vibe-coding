export function ArticleSkeleton() {
  return (
    <div className="flex flex-col overflow-hidden rounded-2xl border border-stone-200 bg-white">
      <div className="h-44 w-full animate-pulse bg-stone-200" />
      <div className="flex flex-1 flex-col gap-3 p-5">
        <div className="flex items-center gap-2">
          <div className="h-5 w-16 animate-pulse rounded-full bg-stone-200" />
          <div className="h-4 w-24 animate-pulse rounded bg-stone-200" />
        </div>
        <div className="h-6 w-full animate-pulse rounded bg-stone-200" />
        <div className="h-6 w-4/5 animate-pulse rounded bg-stone-200" />
        <div className="mt-1 space-y-2">
          <div className="h-4 w-full animate-pulse rounded bg-stone-100" />
          <div className="h-4 w-5/6 animate-pulse rounded bg-stone-100" />
        </div>
        <div className="mt-auto flex items-center justify-between pt-4">
          <div className="h-8 w-28 animate-pulse rounded-lg bg-stone-200" />
          <div className="h-8 w-20 animate-pulse rounded-lg bg-stone-200" />
        </div>
      </div>
    </div>
  );
}
