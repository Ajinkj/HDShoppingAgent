"use client";

import React, { useState, useEffect, useRef } from 'react';
import { Send, Loader2, ShoppingCart } from 'lucide-react';
import ProductCarousel from '@/components/ProductCarousel';
import CartModal from '@/components/CartModal';

export default function ChatPage() {
  const [sessionId, setSessionId] = useState<string>('');
  const [input, setInput] = useState('');
  const [messages, setMessages] = useState<Array<{ role: 'user' | 'agent'; text: string; products?: any[] }>>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isCartOpen, setIsCartOpen] = useState(false);
  const [cartCount, setCartCount] = useState(0);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let sid = sessionStorage.getItem('hd_session_id');
    if (!sid) {
      sid = crypto.randomUUID();
      sessionStorage.setItem('hd_session_id', sid);
    }
    setSessionId(sid);
  }, []);

  const fetchCartCount = async () => {
    if (!sessionId) return;
    try {
      const res = await fetch(`http://localhost:8000/cart/${sessionId}`);
      if (res.ok) {
        const data = await res.json();
        setCartCount(data.items?.length || 0);
      }
    } catch (e) {
      console.error(e);
    }
  };

  useEffect(() => {
    if (sessionId) {
      fetchCartCount();
    }
  }, [sessionId]);

  useEffect(() => {
    const handleCartUpdate = () => {
      fetchCartCount();
    };
    const handleOpenCart = () => setIsCartOpen(true);
    
    window.addEventListener('cartUpdated', handleCartUpdate);
    window.addEventListener('openCart', handleOpenCart);
    return () => {
      window.removeEventListener('cartUpdated', handleCartUpdate);
      window.removeEventListener('openCart', handleOpenCart);
    };
  }, [sessionId]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const handleProductSelect = async (code: string, title: string) => {
    if (!sessionId || isLoading) return;
    const userMsg = `I'd like the ${title} (code: ${code})`;
    setMessages(prev => [...prev, { role: 'user', text: userMsg }]);
    setIsLoading(true);
    try {
      const res = await fetch('http://localhost:8000/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: `__SELECT_PRODUCT__:${code}`, session_id: sessionId })
      });
      if (!res.ok) throw new Error('API Error');
      const data = await res.json();
      setMessages(prev => [...prev, { role: 'agent', text: data.response, products: data.products }]);
      if (data.cart_updated) {
        window.dispatchEvent(new Event('cartUpdated'));
      }
    } catch (err) {
      console.error(err);
      setMessages(prev => [...prev, { role: 'agent', text: 'Error connecting to agent backend.' }]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || !sessionId || isLoading) return;

    const userMsg = input.trim();
    setInput('');
    setMessages(prev => [...prev, { role: 'user', text: userMsg }]);
    setIsLoading(true);

    try {
      const res = await fetch('http://localhost:8000/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: userMsg, session_id: sessionId })
      });

      if (!res.ok) throw new Error('API Error');
      const data = await res.json();
      
      setMessages(prev => [...prev, { 
        role: 'agent', 
        text: data.response,
        products: data.products 
      }]);
      if (data.cart_updated) {
        window.dispatchEvent(new Event('cartUpdated'));
      }
    } catch (err) {
      console.error(err);
      setMessages(prev => [...prev, { role: 'agent', text: "Error connecting to Harley-Davidson Agent backend. Is it running on port 8000?" }]);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="flex flex-col h-screen bg-white">
      {/* Header */}
      <header className="bg-black/95 backdrop-blur-md border-b border-white/10 p-5 flex items-center justify-between shadow-lg z-10 shrink-0 sticky top-0">
        <div className="flex items-center gap-3 w-full max-w-4xl mx-auto relative">
          <h1 className="text-white font-sans font-black tracking-widest uppercase text-xl flex items-center gap-2">
            <span className="text-orange-500">H-D</span> AI Agent
          </h1>
          <div className="ml-auto flex items-center gap-4">
            <div className="hidden sm:flex items-center gap-2 text-xs font-bold text-gray-400 tracking-wider uppercase">
               <span className="w-2 h-2 rounded-full bg-green-500 animate-pulse"></span> Network Active
            </div>
            <button 
              onClick={() => setIsCartOpen(true)}
              className="p-2 text-white hover:text-orange-500 transition-colors relative"
            >
              <ShoppingCart size={24} />
              {cartCount > 0 && (
                <span className="absolute 0 top-0 right-0 -mt-1 -mr-1 flex h-4 w-4 items-center justify-center rounded-full bg-orange-500 text-[10px] font-bold text-white">
                  {cartCount}
                </span>
              )}
            </button>
          </div>
        </div>
      </header>

      {/* Chat Area */}
      <main className="flex-1 overflow-y-auto p-4 md:p-8 flex flex-col gap-6 hide-scrollbar relative">
        {messages.length === 0 && (
          <div className="flex flex-col items-center justify-center h-full text-center text-gray-400 max-w-lg mx-auto">
            <div className="bg-white p-8 rounded-2xl border border-gray-100 shadow-xl shadow-gray-100/50 transform hover:scale-105 transition-all duration-500">
              <h2 className="text-2xl font-black text-gray-900 mb-3 uppercase tracking-wider">Start Your Engine</h2>
              <p className="text-sm font-medium text-gray-500 leading-relaxed">Need help finding the right gear or parts? Let's hit the road. <br/><br/><span className="italic">"Find me a lightweight helmet"</span></p>
            </div>
          </div>
        )}

        {messages.map((msg, idx) => (
          <div key={idx} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start w-full'}`}>
            <div className={`
              max-w-3xl flex flex-col gap-3 flex-shrink-0 sm:max-w-full
              ${msg.role === 'user' ? 'items-end' : 'items-start w-full sm:w-11/12 md:w-10/12'}
            `}>
              <div className={`
                p-5 shadow-sm 
                ${msg.role === 'user' ? 'bg-orange-500 text-white ml-12 rounded-2xl rounded-tr-sm' : 'bg-white text-gray-900 border border-gray-100 rounded-2xl rounded-tl-sm w-full'}
              `}>
                <p className="font-sans leading-relaxed text-sm md:text-base whitespace-pre-wrap font-medium">
                  {msg.text}
                </p>
                {msg.products && msg.products.length > 0 && (
                  <ProductCarousel products={msg.products} onSelectProduct={handleProductSelect} />
                )}
              </div>
            </div>
          </div>
        ))}
        {isLoading && (
          <div className="flex justify-start">
             <div className="bg-gray-100 p-4 rounded-sm border border-gray-200 shadow-sm flex gap-3 items-center">
               <Loader2 className="animate-spin text-orange-500" size={20} />
               <span className="text-sm text-gray-500">Searching inventory...</span>
             </div>
          </div>
        )}
        <div ref={messagesEndRef} />
      </main>

      {/* Input Area */}
      <div className="bg-white border-t border-gray-100 p-4 shrink-0 shadow-2xl relative z-20">
        <div className="max-w-4xl mx-auto">
          <form onSubmit={handleSubmit} className="flex gap-3">
            <input 
              type="text" 
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Searching for riding gear..."
              className="flex-1 border border-gray-200 bg-gray-50 p-4 rounded-xl font-sans focus:outline-none focus:ring-2 focus:ring-orange-500 focus:bg-white transition-all"
            />
            <button 
              type="submit"
              disabled={isLoading || !input.trim()}
              className="bg-black hover:bg-gray-800 text-white px-8 rounded-xl flex items-center gap-2 justify-center transition-all disabled:opacity-50 disabled:cursor-not-allowed font-bold tracking-wider uppercase text-sm"
            >
              Send <Send size={18} />
            </button>
          </form>
          <div className="text-center mt-3 text-[10px] text-gray-400 font-sans tracking-widest uppercase font-bold">
             Authorized Harley-Davidson Commerce Access
          </div>
        </div>
      </div>
      
      {isCartOpen && sessionId && (
        <CartModal sessionId={sessionId} onClose={() => setIsCartOpen(false)} />
      )}
    </div>
  );
}
