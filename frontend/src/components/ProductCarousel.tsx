import React, { useState } from 'react';
import { PlusCircle } from 'lucide-react';
import ProductCard from './ProductCard';

interface Product {
  baseProductCode: string;
  pid?: string;
  title?: string;
  priceFormatted?: string;
  primaryThumbnailUrl?: string;
}

interface ProductCarouselProps {
  products: Product[];
  onSelectProduct?: (code: string, title: string) => void;
}

export default function ProductCarousel({ products, onSelectProduct }: ProductCarouselProps) {
  const [visibleCount, setVisibleCount] = useState(5);

  if (!products || products.length === 0) return null;

  const visibleProducts = products.slice(0, visibleCount);
  const hasMore = visibleCount < products.length;

  return (
    <div className="w-full mt-4 mb-2 overflow-hidden">
      <div className="flex gap-4 overflow-x-auto pb-4 snap-x pr-4" style={{scrollbarWidth: 'thin'}}>
        {visibleProducts.map((p, i) => (
          <div key={p.baseProductCode || i} className="snap-start flex-shrink-0">
             <ProductCard {...p} onSelectProduct={onSelectProduct} />
          </div>
        ))}
        
        {hasMore && (
          <div 
            onClick={() => setVisibleCount(prev => prev + 5)}
            className="snap-start flex-shrink-0 flex items-center justify-center w-56 border-2 border-dashed border-gray-300 rounded-lg bg-gray-50 hover:bg-gray-100 hover:border-orange-500 transition-colors cursor-pointer group"
          >
            <div className="flex flex-col items-center gap-2 text-gray-500 group-hover:text-orange-500">
               <PlusCircle size={32} />
               <span className="font-semibold text-sm uppercase tracking-wider">Load More</span>
               <span className="text-xs">{products.length - visibleCount} items left</span>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
