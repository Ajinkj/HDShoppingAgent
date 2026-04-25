import React from 'react';
import { ExternalLink } from 'lucide-react';

interface ProductCardProps {
  baseProductCode: string;
  pid?: string;
  title?: string;
  priceFormatted?: string;
  primaryThumbnailUrl?: string;
}

export default function ProductCard({
  baseProductCode,
  pid,
  title,
  priceFormatted,
  primaryThumbnailUrl
}: ProductCardProps) {
  const handleClick = () => {
    console.log('Clicked Product:', baseProductCode);
  };

  // Ensure URLs starting with // get prefixed with https:
  const imageSrc = primaryThumbnailUrl?.startsWith('//') 
    ? `https:${primaryThumbnailUrl}` 
    : primaryThumbnailUrl;

  return (
    <div 
      className="flex-shrink-0 w-64 bg-white border border-gray-200 shadow-sm cursor-pointer hover:shadow-md transition-shadow rounded-sm overflow-hidden flex flex-col group h-full"
      onClick={handleClick}
    >
      <div className="h-48 w-full bg-gray-100 flex items-center justify-center p-4 relative overflow-hidden">
        {imageSrc ? (
          <img 
            src={imageSrc} 
            alt={title || "Harley-Davidson Product"} 
            className="max-h-full max-w-full object-contain group-hover:scale-105 transition-transform duration-300"
            onError={(e) => {
              (e.target as HTMLImageElement).src = 'https://via.placeholder.com/200?text=Harley-Davidson';
            }}
          />
        ) : (
          <span className="text-gray-400 text-sm">No Image Available</span>
        )}
      </div>
      <div className="p-4 flex flex-col flex-grow">
        <h3 className="text-gray-900 font-sans text-sm font-medium line-clamp-2 min-h-[40px] leading-tight">
          {title || "Harley-Davidson Product"}
        </h3>
        <div className="mt-auto pt-3 flex items-center justify-between">
          <span className="text-orange-500 font-bold tracking-tight">
            {priceFormatted || "View Details"}
          </span>
          <button className="text-gray-400 hover:text-orange-500 transition-colors">
             <ExternalLink size={16} />
          </button>
        </div>
      </div>
    </div>
  );
}
