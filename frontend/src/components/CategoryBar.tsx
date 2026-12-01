import type { NewsCategory } from "../types/news";

export const CATEGORIES: NewsCategory[] = ["Tech", "Finance", "Global", "Sports"];

interface CategoryBarProps {
  activeCategory: NewsCategory;
  onSelectCategory: (category: NewsCategory) => void;
  isDiscoveryActive: boolean;
  onResetDiscovery: () => void;
}

export function CategoryBar({
  activeCategory,
  onSelectCategory,
  isDiscoveryActive,
  onResetDiscovery,
}: CategoryBarProps) {
  return (
    <div className="sticky top-0 z-30 border-b border-stone-200 bg-white/95 backdrop-blur-sm">
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 overflow-x-auto px-4 py-3 sm:px-6 lg:px-8">
        <div className="flex items-center gap-2">
          <span className="mr-1 hidden text-xs font-semibold uppercase tracking-wider text-slate-400 sm:inline">
            Sections
          </span>
          {CATEGORIES.map((category) => {
            const isSelected = !isDiscoveryActive && activeCategory === category;
            return (
              <button
                key={category}
                type="button"
                onClick={() => onSelectCategory(category)}
                className={`shrink-0 rounded-full px-4 py-1.5 text-sm font-medium transition-colors ${
                  isSelected
                    ? "bg-slate-900 text-white shadow-xs"
                    : "border border-stone-200 bg-stone-50 text-slate-700 hover:border-stone-300 hover:bg-stone-100"
                }`}
              >
                {category}
              </button>
            );
          })}
        </div>

        {isDiscoveryActive && (
          <button
            type="button"
            onClick={onResetDiscovery}
            className="shrink-0 text-xs font-medium text-indigo-700 hover:text-indigo-900 hover:underline"
          >
            Back to {activeCategory} feed
          </button>
        )}
      </div>
    </div>
  );
}
