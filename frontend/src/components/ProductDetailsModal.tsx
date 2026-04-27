import React, { useEffect, useState } from 'react';
import { X, Loader2, Link, Truck } from 'lucide-react';

interface ProductVariant {
  code: string;
  size: string;
  color: string;
  priceFormatted: string;
  retailPriceFormatted: string;
  displaySalePrice: boolean;
  availableQuantity: number;
}

interface ProductDetails {
  baseProductCode: string;
  name: string;
  hdAverageRating: number;
  hdNumberOfReviews: number;
  retailPriceFormatted: string;
  priceFormatted: string;
  description?: string;
  estimatedShippingTime?: string;
}

interface ProductDetailsModalProps {
  baseProductCode: string;
  onClose: () => void;
}

export default function ProductDetailsModal({ baseProductCode, onClose }: ProductDetailsModalProps) {
  const [details, setDetails] = useState<ProductDetails | null>(null);
  const [variants, setVariants] = useState<ProductVariant[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedSize, setSelectedSize] = useState<string | null>(null);
  const [deliveryOption, setDeliveryOption] = useState<string>('Standard Delivery (3-5 Business Days)');
  const [isAddingToCart, setIsAddingToCart] = useState(false);
  const [addSuccess, setAddSuccess] = useState(false);

  const handleAddToCart = async () => {
    const sessionId = sessionStorage.getItem('hd_session_id');
    const isSizeRequired = availableSizes.length > 0;
    if (!sessionId || (isSizeRequired && !selectedSize) || !details) return;
    
    setIsAddingToCart(true);
    setAddSuccess(false);

    try {
      const activeVariant = variants.find(v => v.size === selectedSize) || variants[0];
      let img = (activeVariant as any)?.thumbnailUrl;
      if (img?.startsWith('//')) img = `https:${img}`;
      else if (img?.startsWith('/')) img = `https://www.harley-davidson.com${img}`;

      const res = await fetch('http://localhost:8000/cart/add', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          session_id: sessionId,
          product_code: baseProductCode,
          name: details.name,
          size: selectedSize || 'N/A',
          delivery_option: deliveryOption,
          price_formatted: details.priceFormatted,
          image_url: img
        })
      });

      if (!res.ok) throw new Error('Failed to add to cart');
      
      setAddSuccess(true);
      window.dispatchEvent(new Event('cartUpdated'));
      setTimeout(() => {
        setAddSuccess(false);
        onClose();
        window.dispatchEvent(new Event('openCart'));
      }, 500);
    } catch (err) {
      console.error(err);
    } finally {
      setIsAddingToCart(false);
    }
  };

  useEffect(() => {
    const fetchDetails = async () => {
      try {
        const res = await fetch(`http://localhost:8000/product/${baseProductCode}`);
        if (!res.ok) throw new Error('Failed to fetch product details.');
        const data = await res.json();
        setDetails(data.baseProduct || {});
        setVariants(data.productsAndPrice || []);
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Unknown error');
      } finally {
        setLoading(false);
      }
    };
    fetchDetails();
  }, [baseProductCode]);

  // Deduplicate sizes for display
  const availableSizes = Array.from(new Set(variants.map(v => v.size))).filter(Boolean);
  
  const activeVariant = selectedSize ? variants.find(v => v.size === selectedSize) : variants[0];
  const availableDeliveryOptions = (() => {
    const methods = new Set<string>();
    const source = (activeVariant as any)?.availableActions?.shippingMethodTypes || (details as any)?.availableActions?.shippingMethodTypes;
    if (source && Array.isArray(source)) {
      source.forEach(m => {
        if (m === 'SHIP_TO_DEALER') methods.add('Ship to dealer');
        else if (m === 'SHIP_TO_HOME') methods.add('Ship to home');
        else if (m === 'BOPIS') methods.add('Pick up at dealer');
        else methods.add(m);
      });
    }
    if (methods.size > 0) return Array.from(methods);
    return ['Standard Delivery (3-5 Business Days)', 'Express Delivery (1-2 Business Days)'];
  })();

  useEffect(() => {
    if (availableDeliveryOptions.length > 0 && !availableDeliveryOptions.includes(deliveryOption)) {
      setDeliveryOption(availableDeliveryOptions[0]);
    }
  }, [availableDeliveryOptions, deliveryOption]);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm p-4">
      <div className="bg-white rounded-lg shadow-2xl w-full max-w-2xl overflow-hidden flex flex-col max-h-[90vh]">
        <div className="flex justify-between items-center p-5 border-b border-gray-100 bg-gray-50">
          <h2 className="text-xl font-bold font-sans text-gray-900 tracking-tight">Product Details</h2>
          <button onClick={onClose} className="p-2 bg-white rounded-full text-gray-500 hover:text-gray-900 hover:bg-gray-200 transition">
            <X size={20} />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-6 relative">
          {loading ? (
            <div className="flex flex-col items-center justify-center h-48 space-y-4">
              <Loader2 className="animate-spin text-orange-500" size={32} />
              <p className="text-gray-500 font-medium">Loading inventory...</p>
            </div>
          ) : error ? (
            <div className="text-red-500 text-center py-10 bg-red-50 rounded-lg">{error}</div>
          ) : (
            <div className="flex flex-col md:flex-row gap-8">
              {/* Image Section */}
              <div className="w-full md:w-1/2 flex justify-center items-center bg-gray-50 rounded-lg p-6 min-h-[300px]">
                {(() => {
                  let img = (activeVariant as any)?.thumbnailUrl;
                  if (img?.startsWith('//')) img = `https:${img}`;
                  else if (img?.startsWith('/')) img = `https://www.harley-davidson.com${img}`;
                  
                  return img ? (
                    <img src={img} alt={details?.name} className="max-h-64 object-contain" />
                  ) : (
                    <span className="text-gray-400">No Image</span>
                  );
                })()}
              </div>

              {/* Details Section */}
              <div className="w-full md:w-1/2 space-y-6">
                <div>
                <span className="text-xs font-mono font-semibold text-orange-500 uppercase tracking-wider">{details?.baseProductCode}</span>
                <h1 className="text-2xl font-black text-gray-900 mt-1 uppercase leading-tight">{details?.name}</h1>
                <div className="flex items-center gap-2 mt-2">
                  <div className="flex text-yellow-400 text-sm">{'★'.repeat(Math.round(details?.hdAverageRating || 5))}</div>
                  <span className="text-sm text-gray-500">({details?.hdNumberOfReviews || 0} reviews)</span>
                </div>
              </div>

              <div className="flex items-end gap-3 pb-6 border-b border-gray-100">
                <span className="text-3xl font-black text-gray-900">{details?.priceFormatted}</span>
                {details?.retailPriceFormatted && details.retailPriceFormatted !== details.priceFormatted && (
                  <span className="text-lg text-gray-400 line-through mb-1">{details.retailPriceFormatted}</span>
                )}
              </div>

              {availableSizes.length > 0 && (
                <div>
                  <h3 className="text-sm font-bold text-gray-900 uppercase tracking-wider mb-3">Select Size</h3>
                  <div className="flex flex-wrap gap-2">
                    {availableSizes.map(size => {
                      const variant = variants.find(v => v.size === size);
                      const inStock = variant && variant.availableQuantity > 0;
                      const isSelected = selectedSize === size;
                      return (
                        <button 
                          key={size}
                          onClick={() => inStock && setSelectedSize(size)}
                          disabled={!inStock}
                          className={`
                            px-4 py-3 rounded text-sm font-bold text-center min-w-[3rem] transition-all
                            ${!inStock 
                              ? 'bg-gray-50 text-gray-300 border border-gray-100 cursor-not-allowed opacity-60' 
                              : isSelected
                                ? 'bg-orange-500 text-white border-orange-500 shadow-md ring-2 ring-orange-200'
                                : 'bg-gray-100 text-gray-900 border border-transparent hover:border-gray-900 hover:bg-white'}
                          `}
                        >
                          {size}
                        </button>
                      );
                    })}
                  </div>
                </div>
              )}
              
              <div className="mt-2">
                <h3 className="text-sm font-bold text-gray-900 uppercase tracking-wider mb-3">Delivery Option</h3>
                <div className="flex flex-col gap-2">
                  {availableDeliveryOptions.map(opt => (
                    <label key={opt} className={`flex items-center gap-3 p-3 border rounded cursor-pointer transition-all ${deliveryOption === opt ? 'border-orange-500 bg-orange-50/10 ring-1 ring-orange-500' : 'border-gray-200 hover:border-gray-300 bg-white'}`}>
                      <input type="radio" name="delivery" value={opt} checked={deliveryOption === opt} onChange={() => setDeliveryOption(opt)} className="text-orange-500 focus:ring-orange-500 w-4 h-4" />
                      <span className="text-sm font-medium text-gray-900">{opt}</span>
                    </label>
                  ))}
                </div>
              </div>

              {details?.estimatedShippingTime && (
                <div className="bg-orange-50 bg-opacity-50 border border-orange-100 rounded-lg p-4 flex items-start gap-3">
                  <Truck className="text-orange-500 mt-0.5" size={20} />
                  <div>
                    <h4 className="text-sm font-bold text-gray-900">Delivery Information</h4>
                    <p className="text-sm text-gray-600 mt-1">{details.estimatedShippingTime}</p>
                  </div>
                </div>
              )}
              </div>
            </div>
          )}
        </div>

        {!loading && !error && (
          <div className="p-5 border-t border-gray-100 flex gap-3 bg-white">
            <button 
              onClick={handleAddToCart}
              disabled={(availableSizes.length > 0 && !selectedSize) || isAddingToCart || addSuccess}
              className={`
                flex-1 font-bold uppercase tracking-wider py-4 rounded transition-all transform flex justify-center items-center gap-2
                ${addSuccess ? 'bg-green-500 text-white' : (availableSizes.length === 0 || selectedSize) ? 'bg-black hover:bg-gray-900 text-white active:scale-[0.98]' : 'bg-gray-200 text-gray-400 cursor-not-allowed'}
              `}
            >
              {addSuccess ? 'Added to Cart ✓' : isAddingToCart ? <Loader2 className="animate-spin" size={20} /> : (availableSizes.length === 0 || selectedSize) ? 'Add to Cart' : 'Select a Size'}
            </button>
            <a 
              href={`https://www.harley-davidson.com/us/en/shop/p/${baseProductCode}`} 
              target="_blank" 
              rel="noreferrer"
              className="px-6 py-4 border border-gray-200 rounded hover:bg-gray-50 flex items-center justify-center transition-colors text-gray-900"
            >
              <Link size={20} />
            </a>
          </div>
        )}
      </div>
    </div>
  );
}
