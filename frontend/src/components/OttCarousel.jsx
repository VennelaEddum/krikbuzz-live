import React from 'react';
import { ChevronRight } from 'lucide-react';
import { Link } from 'react-router-dom';

export function OttCarousel({ title, subtitle, seeAllTo, children }) {
  return (
    <section className="space-y-3.5">
      <div className="flex items-end justify-between gap-4">
        <div>
          <h3 className="text-base sm:text-lg font-extrabold tracking-tight text-white uppercase">
            {title}
          </h3>
          {subtitle && <p className="text-xs text-[#A8B5CC] mt-0.5">{subtitle}</p>}
        </div>
        {seeAllTo && (
          <Link
            to={seeAllTo}
            className="text-xs font-semibold text-[#60A5FA] hover:text-white inline-flex items-center gap-0.5 transition shrink-0"
          >
            View All <ChevronRight className="w-4 h-4" />
          </Link>
        )}
      </div>
      <div className="ott-rail">{children}</div>
    </section>
  );
}
