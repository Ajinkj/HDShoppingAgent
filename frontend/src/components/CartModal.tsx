import React, { useEffect, useState } from 'react';
import { X, Loader2, Trash2 } from 'lucide-react';

interface CartItem {
  id: string;
  product_code: string;
  name: string;
  size: string;
  delivery_option: string;
  price_formatted: string;
  image_url: string | null;
}

interface CartModalProps {
  sessionId: string;
  onClose: () => void;
}

export default function CartModal({ sessionId, onClose }: CartModalProps) {
  const [items, setItems] = useState<CartItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [removingId, setRemovingId] = useState<string | null>(null);

  const fetchCart = async () => {
    try {
      const res = await fetch(`http://localhost:8000/cart/${sessionId}`);
      if (!res.ok) throw new Error('Failed to fetch cart.');
      const data = await res.json();
      setItems(data.items || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unknown error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchCart();
  }, [sessionId]);

  const handleRemove = async (itemId: string) => {
    setRemovingId(itemId);
    try {
      const res = await fetch('http://localhost:8000/cart/remove', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id: sessionId, item_id: itemId })
      });
      if (!res.ok) throw new Error('Failed to remove item.');
      await fetchCart();
      window.dispatchEvent(new Event('cartUpdated'));
    } catch (err) {
      console.error(err);
    } finally {
      setRemovingId(null);
    }
  };

  const handleClear = async () => {
    setLoading(true);
    try {
      const res = await fetch('http://localhost:8000/cart/clear', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id: sessionId })
      });
      if (!res.ok) throw new Error('Failed to clear cart.');
      await fetchCart();
      window.dispatchEvent(new Event('cartUpdated'));
    } catch (err) {
      console.error(err);
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-end bg-black/50 backdrop-blur-sm">
      <div className="bg-white shadow-2xl w-full max-w-md h-full flex flex-col transform transition-transform animate-in slide-in-from-right duration-300">
        <div className="flex justify-between items-center p-6 border-b border-gray-100 bg-gray-50 shrink-0">
          <h2 className="text-2xl font-black font-sans text-gray-900 tracking-tight uppercase">Mini Cart</h2>
          <button onClick={onClose} className="p-2 bg-white rounded-full text-gray-500 hover:text-gray-900 hover:bg-gray-200 transition">
            <X size={20} />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-6 relative">
          {loading ? (
            <div className="flex flex-col items-center justify-center h-full space-y-4">
              <Loader2 className="animate-spin text-orange-500" size={32} />
              <p className="text-gray-500 font-medium">Loading cart...</p>
            </div>
          ) : error ? (
            <div className="text-red-500 text-center py-10 bg-red-50 rounded-lg">{error}</div>
          ) : items.length === 0 ? (
            <div className="flex flex-col items-center justify-center h-full text-center space-y-4">
              <div className="w-24 h-24 bg-gray-100 rounded-full flex items-center justify-center">
                <span className="text-4xl">🛒</span>
              </div>
              <div>
                <h3 className="text-xl font-bold text-gray-900">Your cart is empty</h3>
                <p className="text-gray-500 mt-2">Looks like you haven't added anything yet.</p>
              </div>
              <button onClick={onClose} className="mt-4 px-6 py-3 bg-black text-white font-bold uppercase rounded hover:bg-gray-800 transition">
                Start Shopping
              </button>
            </div>
          ) : (
            <div className="space-y-6">
              {items.map((item) => (
                <div key={item.id} className="flex gap-4 p-4 border border-gray-100 rounded-xl bg-white shadow-sm relative group">
                  <div className="w-24 h-24 bg-gray-50 rounded-lg flex items-center justify-center overflow-hidden shrink-0">
                    {item.image_url ? (
                      <img src={item.image_url} alt={item.name} className="w-full h-full object-contain p-2" />
                    ) : (
                      <span className="text-gray-400 text-xs">No Image</span>
                    )}
                  </div>
                  <div className="flex-1 min-w-0 flex flex-col">
                    <h4 className="text-sm font-bold text-gray-900 truncate uppercase" title={item.name}>{item.name}</h4>
                    <p className="text-xs text-gray-500 mt-1 font-mono">{item.product_code}</p>
                    
                    <div className="mt-2 space-y-1">
                      <div className="flex items-center gap-2">
                        {item.size !== 'N/A' && <span className="text-xs font-semibold bg-gray-100 px-2 py-1 rounded text-gray-700">Size: {item.size}</span>}
                      </div>
                      <p className="text-xs text-orange-600 font-medium">{item.delivery_option}</p>
                    </div>
                    
                    <div className="mt-auto pt-3 flex items-center justify-between">
                      <span className="font-black text-gray-900">{item.price_formatted}</span>
                      <button 
                        onClick={() => handleRemove(item.id)}
                        disabled={removingId === item.id}
                        className="text-xs font-bold text-gray-400 hover:text-red-500 transition-colors uppercase tracking-wider flex items-center gap-1"
                      >
                        {removingId === item.id ? <Loader2 className="animate-spin" size={12} /> : 'Remove'}
                      </button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {items.length > 0 && !loading && !error && (
          <div className="p-6 border-t border-gray-100 bg-white shrink-0 space-y-4 shadow-[0_-10px_40px_-15px_rgba(0,0,0,0.1)]">
            <button 
              onClick={handleClear}
              className="w-full text-center text-sm text-gray-500 hover:text-red-500 font-medium transition"
            >
              Clear Cart
            </button>
            <button className="w-full bg-orange-500 hover:bg-orange-600 text-white font-bold uppercase tracking-wider py-4 rounded transition-all transform active:scale-[0.98] shadow-lg shadow-orange-500/30">
              Go to Cart
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
