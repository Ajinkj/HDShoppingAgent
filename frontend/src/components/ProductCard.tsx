import React, { useState } from 'react';
import { ExternalLink, CheckCircle } from 'lucide-react';
import ProductDetailsModal from './ProductDetailsModal';

interface ProductCardProps {
  baseProductCode: string;
  pid?: string;
  title?: string;
  priceFormatted?: string;
  primaryThumbnailUrl?: string;
  onSelectProduct?: (code: string, title: string) => void;
}

export default function ProductCard({
  baseProductCode,
  pid,
  title,
  priceFormatted,
  primaryThumbnailUrl,
  onSelectProduct
}: ProductCardProps) {
  const [showModal, setShowModal] = useState(false);

  const handleClick = () => {
    setShowModal(true);
  };

  let imageSrc = primaryThumbnailUrl;
  if (imageSrc?.startsWith('//')) {
    imageSrc = `https:${imageSrc}`;
  } else if (imageSrc?.startsWith('/')) {
    imageSrc = `https://www.harley-davidson.com${imageSrc}`;
  }

  return (
    <>
      <div 
        className="flex-shrink-0 w-64 bg-white border border-gray-100 shadow-sm cursor-pointer hover:shadow-xl hover:-translate-y-1 transition-all duration-300 rounded-lg overflow-hidden flex flex-col group h-full"
        onClick={handleClick}
      >
        <div className="h-48 w-full bg-[#f4f4f4] flex items-center justify-center p-6 relative overflow-hidden group-hover:bg-gray-100 transition-colors">
          {imageSrc ? (
            <img 
              src={imageSrc} 
              alt={title || "Harley-Davidson Product"} 
              className="max-h-full max-w-full object-contain mix-blend-multiply group-hover:scale-110 transition-transform duration-500 ease-out"
              onError={(e) => {
                (e.target as HTMLImageElement).src = 'https://via.placeholder.com/200?text=Harley-Davidson';
              }}
            />
          ) : (
            <span className="text-gray-400 text-sm font-medium">No Image Available</span>
          )}
        </div>
        <div className="p-5 flex flex-col flex-grow bg-white">
          <h3 className="text-gray-900 font-sans text-sm font-bold line-clamp-2 min-h-[40px] leading-tight uppercase tracking-wide">
            {title || "Harley-Davidson Product"}
          </h3>
          <div className="mt-auto pt-4 flex items-center justify-between">
            <span className="text-orange-500 font-black tracking-tight text-lg">
              {priceFormatted || "View Details"}
            </span>
            <button className="text-gray-300 hover:text-orange-500 transition-colors transform hover:scale-110" onClick={(e) => e.stopPropagation()}>
               <ExternalLink size={18} />
            </button>
          </div>
          {onSelectProduct && (
            <button
              onClick={(e) => { e.stopPropagation(); onSelectProduct(baseProductCode, title || baseProductCode); }}
              className="mt-3 w-full flex items-center justify-center gap-2 py-2 px-3 bg-orange-500 hover:bg-orange-600 text-white text-xs font-bold uppercase tracking-wider rounded transition-all active:scale-95"
            >
              <CheckCircle size={14} /> Select This
            </button>
          )}
        </div>
      </div>
      
      {showModal && (
        <ProductDetailsModal 
          baseProductCode={baseProductCode} 
          onClose={() => setShowModal(false)} 
        />
      )}
    </>
  );
}
