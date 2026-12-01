import React from 'react'
import { Plus, Trash2, MessageSquare, Flag, X } from 'lucide-react'

export default function ChatSidebar({
  chats,
  activeChatId,
  onSelectChat,
  onNewChat,
  onDeleteChat,
  isOpen,
  onClose,
}) {
  return (
    <>
      {/* Mobile backdrop */}
      {isOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/70 backdrop-blur-xs lg:hidden"
          onClick={onClose}
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-72 flex-col border-r border-zinc-800/80 bg-[#0d0d10] transition-transform duration-200 lg:static lg:translate-x-0 ${
          isOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        {/* Top Brand + Close on mobile */}
        <div className="flex items-center justify-between border-b border-zinc-800/80 px-4 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#e10600] text-white shadow-md shadow-[#e10600]/20">
              <Flag className="h-4 w-4" />
            </div>
            <div>
              <div className="text-sm font-extrabold tracking-tight text-white">
                F1 <span className="text-[#e10600]">KNOWLEDGE</span>
              </div>
              <div className="text-[11px] text-zinc-400">FastF1 + FIA Rules RAG</div>
            </div>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-zinc-400 hover:bg-zinc-800 hover:text-white lg:hidden"
            aria-label="Close sidebar"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* New Chat Button */}
        <div className="p-3">
          <button
            onClick={() => {
              onNewChat()
              onClose?.()
            }}
            className="flex w-full items-center justify-center gap-2 rounded-xl border border-[#e10600]/50 bg-[#e10600] px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-[#c80500] active:scale-[0.99] cursor-pointer"
          >
            <Plus className="h-4 w-4" />
            New Chat
          </button>
        </div>

        {/* Chat History List */}
        <div className="px-4 pb-1 pt-2 text-[11px] font-semibold uppercase tracking-wider text-zinc-500">
          Past Sessions
        </div>

        <div className="flex-1 space-y-1 overflow-y-auto px-3 pb-4">
          {chats.length === 0 ? (
            <div className="rounded-xl border border-dashed border-zinc-800 px-3 py-6 text-center text-xs text-zinc-500">
              No saved chats yet. Ask a Formula 1 question to start!
            </div>
          ) : (
            chats.map((chat) => {
              const isActive = chat.chat_id === activeChatId
              return (
                <div
                  key={chat.chat_id}
                  onClick={() => {
                    onSelectChat(chat.chat_id)
                    onClose?.()
                  }}
                  className={`group flex cursor-pointer items-center justify-between gap-2 rounded-xl px-3 py-2.5 text-sm transition ${
                    isActive
                      ? 'border border-[#e10600]/40 bg-zinc-900 text-white'
                      : 'border border-transparent text-zinc-400 hover:bg-zinc-900/70 hover:text-zinc-200'
                  }`}
                >
                  <div className="flex min-w-0 items-center gap-2.5">
                    <MessageSquare
                      className={`h-4 w-4 shrink-0 ${
                        isActive ? 'text-[#e10600]' : 'text-zinc-500'
                      }`}
                    />
                    <span className="truncate text-xs font-medium">
                      {chat.title || 'New F1 Chat'}
                    </span>
                  </div>
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation()
                      onDeleteChat(chat.chat_id)
                    }}
                    title="Delete chat"
                    aria-label="Delete chat"
                    className="shrink-0 rounded-md p-1 text-zinc-500 opacity-70 transition hover:bg-zinc-800 hover:text-[#ff4d47] group-hover:opacity-100"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              )
            })
          )}
        </div>

        {/* Footer Info */}
        <div className="border-t border-zinc-800/80 px-4 py-3 text-[11px] text-zinc-500">
          <div className="flex items-center justify-between">
            <span>Telemetry</span>
            <span className="font-mono text-zinc-400">FastF1 Cache</span>
          </div>
          <div className="mt-1 flex items-center justify-between">
            <span>Scope</span>
            <span className="text-[#e10600] font-semibold">F1 Only</span>
          </div>
        </div>
      </aside>
    </>
  )
}
