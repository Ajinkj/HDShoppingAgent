import React from 'react';
import ProductCard from './ProductCard';

interface Product {
  baseProductCode: string;
  pid?: string;
  title?: string;
  priceFormatted?: string;
  primaryThumbnailUrl?: string;
}

export default function ProductCarousel({ products }: { products: Product[] }) {
  if (!products || products.length === 0) return null;

  return (
    <div className="w-full mt-4 mb-2 overflow-hidden">
      <div className="flex gap-4 overflow-x-auto pb-4 snap-x pr-4" style={{scrollbarWidth: 'thin'}}>
        {products.map((p, i) => (
          <div key={p.baseProductCode || i} className="snap-start flex-shrink-0">
             <ProductCard {...p} />
          </div>
        ))}
      </div>
    </div>
  );
}
