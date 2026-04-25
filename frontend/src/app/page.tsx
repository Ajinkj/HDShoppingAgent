"use client";

import React, { useState, useEffect, useRef } from 'react';
import { Send, Loader2 } from 'lucide-react';
import ProductCarousel from '@/components/ProductCarousel';

export default function ChatPage() {
  const [sessionId, setSessionId] = useState<string>('');
  const [input, setInput] = useState('');
  const [messages, setMessages] = useState<Array<{ role: 'user' | 'agent'; text: string; products?: any[] }>>([]);
  const [isLoading, setIsLoading] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let sid = sessionStorage.getItem('hd_session_id');
    if (!sid) {
      sid = crypto.randomUUID();
      sessionStorage.setItem('hd_session_id', sid);
    }
    setSessionId(sid);
  }, []);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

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
      <header className="bg-gray-900 border-b-4 border-orange-500 p-4 flex items-center justify-between shadow-md z-10 shrink-0">
        <h1 className="text-white font-sans font-bold tracking-wider uppercase text-lg flex items-center gap-2">
          H-D <span className="text-orange-500 font-light">Commerce Agent</span>
        </h1>
        <div className="text-xs text-gray-400 font-mono">POC Phase 1</div>
      </header>

      {/* Chat Area */}
      <main className="flex-1 overflow-y-auto p-4 md:p-8 flex flex-col gap-6 hide-scrollbar relative">
        {messages.length === 0 && (
          <div className="flex flex-col items-center justify-center h-full text-center text-gray-500 max-w-lg mx-auto">
            <div className="bg-gray-100 p-6 rounded-sm border border-gray-200">
              <h2 className="text-xl font-bold text-gray-900 mb-2 uppercase tracking-wide">Ready to search</h2>
              <p className="text-sm">Describe the motorcycle, gear, or parts you're looking for. Example: <br/><br/><i>"Show me open face helmets"</i></p>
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
                p-4 rounded-sm shadow-sm
                ${msg.role === 'user' ? 'bg-gray-900 text-white ml-12' : 'bg-gray-100 text-gray-900 border border-gray-200 w-full'}
              `}>
                <p className="font-sans leading-relaxed text-sm md:text-base whitespace-pre-wrap">
                  {msg.text}
                </p>
                {msg.products && msg.products.length > 0 && (
                  <ProductCarousel products={msg.products} />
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
      <div className="bg-white border-t border-gray-200 p-4 shrink-0 shadow-[0_-4px_6px_-1px_rgba(0,0,0,0.05)]">
        <div className="max-w-4xl mx-auto">
          <form onSubmit={handleSubmit} className="flex gap-2">
            <input 
              type="text" 
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Searching for riding gear..."
              className="flex-1 border-2 border-gray-200 p-3 rounded-sm font-sans focus:outline-none focus:border-gray-900 transition-colors"
            />
            <button 
              type="submit"
              disabled={isLoading || !input.trim()}
              className="bg-orange-500 hover:bg-orange-600 text-white p-3 px-6 rounded-sm flex items-center gap-2 justify-center transition-colors disabled:opacity-50 disabled:cursor-not-allowed font-bold tracking-wide uppercase text-sm"
            >
              Send <Send size={18} />
            </button>
          </form>
          <div className="text-center mt-3 text-xs text-gray-400 font-sans tracking-wide">
             Proof of Concept • Powered by actual Live Site JSON intercept APIs
          </div>
        </div>
      </div>
    </div>
  );
}
