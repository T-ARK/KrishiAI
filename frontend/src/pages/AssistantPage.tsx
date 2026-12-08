import React, { useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  AlertTriangle,
  Bot,
  Check,
  Copy,
  Eraser,
  ImagePlus,
  Mic,
  MicOff,
  Plus,
  Send,
  ShieldAlert,
  Trash2,
  Volume2,
  VolumeX,
} from 'lucide-react'
import { Badge, Button, Card, Textarea } from '@/components/ui/primitives'
import { SpeederLoader } from '@/components/ui/SpeederLoader'
import { LanguageSelector } from '@/components/layout/LanguageSelector'
import { api, resolveAssetUrl } from '@/lib/api'
import { useI18n } from '@/lib/i18n'
import {
  speakText,
  startVoiceRecognition,
  stopSpeaking,
  type VoiceListenerHandle,
} from '@/lib/speech'

export function AssistantPage() {
  const { t, tArray, language } = useI18n()
  const queryClient = useQueryClient()
  const [searchParams] = useSearchParams()

  const [activeConvId, setActiveConvId] = useState<number | null>(null)
  const [inputText, setInputText] = useState(searchParams.get('q') || '')

  useEffect(() => {
    const qParam = searchParams.get('q')
    if (qParam) {
      setInputText(qParam)
    }
  }, [searchParams])
  const [attachedFile, setAttachedFile] = useState<File | null>(null)
  const [attachedPreview, setAttachedPreview] = useState<string | null>(null)
  const attachedPreviewRef = useRef<string | null>(null)
  const [copiedId, setCopiedId] = useState<number | null>(null)

  const replaceAttachedPreview = (nextUrl: string | null) => {
    if (attachedPreviewRef.current && attachedPreviewRef.current !== nextUrl) {
      URL.revokeObjectURL(attachedPreviewRef.current)
    }
    attachedPreviewRef.current = nextUrl
    setAttachedPreview(nextUrl)
  }
  const [speakingId, setSpeakingId] = useState<number | null>(null)
  const [isListening, setIsListening] = useState(false)
  const [voiceError, setVoiceError] = useState<string | null>(null)
  const listenerRef = useRef<VoiceListenerHandle | null>(null)
  const bottomRef = useRef<HTMLDivElement | null>(null)

  const convsQuery = useQuery({
    queryKey: ['ai-conversations'],
    queryFn: () => api.get<any[]>('/api/ai/conversations'),
  })

  const detailQuery = useQuery({
    queryKey: ['ai-conversation', activeConvId],
    enabled: activeConvId !== null,
    queryFn: () => api.get<any>(`/api/ai/conversations/${activeConvId}`),
  })

  const sendMutation = useMutation({
    mutationFn: async () => {
      if (attachedFile) {
        const fd = new FormData()
        fd.append('message', inputText.trim())
        fd.append('language', language)
        if (activeConvId !== null) fd.append('conversation_id', String(activeConvId))
        fd.append('image', attachedFile)
        return api.post<any>('/api/ai/chat/with-image', fd)
      }
      return api.post<any>('/api/ai/chat', {
        message: inputText.trim(),
        conversation_id: activeConvId,
        language,
      })
    },
    onSuccess: (data) => {
      setInputText('')
      setAttachedFile(null)
      replaceAttachedPreview(null)
      setActiveConvId(data.conversation_id)
      queryClient.invalidateQueries({ queryKey: ['ai-conversations'] })
      queryClient.invalidateQueries({ queryKey: ['ai-conversation', data.conversation_id] })
    },
  })

  const deleteConvMutation = useMutation({
    mutationFn: (id: number) => api.delete(`/api/ai/conversations/${id}`),
    onSuccess: (_, id) => {
      if (activeConvId === id) setActiveConvId(null)
      queryClient.invalidateQueries({ queryKey: ['ai-conversations'] })
    },
  })

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [detailQuery.data?.messages?.length, sendMutation.isPending])

  useEffect(() => {
    return () => {
      listenerRef.current?.stop()
      stopSpeaking()
    }
  }, [])

  useEffect(() => {
    return () => {
      if (attachedPreviewRef.current) {
        URL.revokeObjectURL(attachedPreviewRef.current)
        attachedPreviewRef.current = null
      }
    }
  }, [])

  const toggleVoiceInput = () => {
    setVoiceError(null)
    if (isListening) {
      listenerRef.current?.stop()
      setIsListening(false)
      return
    }
    setIsListening(true)
    const handle = startVoiceRecognition(
      language,
      (transcript) => setInputText(transcript),
      (err) => setVoiceError(err),
      () => setIsListening(false),
    )
    if (!handle) {
      setIsListening(false)
    } else {
      listenerRef.current = handle
    }
  }

  const handleCopy = (msg: any) => {
    const s = msg.structured_response
    const text = s
      ? `${s.crop} - ${s.problem}\n\nRecommendations:\n${(s.recommendations || []).join('\n')}`
      : msg.content
    navigator.clipboard.writeText(text)
    setCopiedId(msg.id)
    setTimeout(() => setCopiedId(null), 1500)
  }

  const handleSpeak = (msg: any) => {
    if (speakingId === msg.id) {
      stopSpeaking()
      setSpeakingId(null)
      return
    }
    const s = msg.structured_response
    const speechBody = s
      ? `${s.problem}. ${(s.recommendations || []).slice(0, 2).join('. ')}`
      : msg.content
    setSpeakingId(msg.id)
    speakText(
      speechBody,
      language,
      () => setSpeakingId(msg.id),
      () => setSpeakingId(null),
    )
  }

  const suggestions = tArray<string>('assistant.suggestions')
  const messages = detailQuery.data?.messages || []
  const safeAttachedPreview = resolveAssetUrl(attachedPreview)

  return (
    <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
      {/* Left Conversation History Sidebar */}
      <Card className="flex flex-col justify-between p-4 lg:col-span-3">
        <div>
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-bold">{t('assistant.history')}</h2>
            <Button
              size="sm"
              variant="outline"
              onClick={() => {
                setActiveConvId(null)
                setAttachedFile(null)
                replaceAttachedPreview(null)
              }}
              className="gap-1"
            >
              <Plus className="h-3.5 w-3.5" /> {t('assistant.newChat')}
            </Button>
          </div>

          <div className="max-h-[420px] space-y-1.5 overflow-y-auto">
            {(convsQuery.data || []).map((c) => (
              <div
                key={c.id}
                className={`group flex items-center justify-between rounded-xl px-3 py-2 text-xs transition ${
                  activeConvId === c.id
                    ? 'bg-[#166534] text-white dark:bg-[#84CC16] dark:text-slate-950'
                    : 'bg-slate-50 text-slate-700 hover:bg-slate-100 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800'
                }`}
              >
                <button
                  type="button"
                  onClick={() => setActiveConvId(c.id)}
                  className="flex-1 truncate text-left font-medium"
                >
                  {c.title}
                </button>
                <button
                  type="button"
                  aria-label="Delete conversation"
                  onClick={() => deleteConvMutation.mutate(c.id)}
                  className="ml-2 opacity-60 hover:opacity-100"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            ))}
          </div>
        </div>

        <Button
          variant="ghost"
          size="sm"
          onClick={() => {
            setActiveConvId(null)
            setInputText('')
            setAttachedFile(null)
            replaceAttachedPreview(null)
          }}
          className="mt-4 w-full justify-start gap-2 text-slate-500"
        >
          <Eraser className="h-4 w-4" />
          {t('assistant.clearChat')}
        </Button>
      </Card>

      {/* Main Chat Canvas */}
      <Card className="flex min-h-[620px] flex-col justify-between lg:col-span-9">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3 border-b border-slate-300 pb-4 dark:border-slate-800">
          <div className="flex items-center gap-2.5">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-50 text-[#166534] dark:bg-emerald-950/60 dark:text-[#84CC16]">
              <Bot className="h-5 w-5" />
            </div>
            <div>
              <h1 className="font-display text-xl font-bold">{t('assistant.title')}</h1>
              <p className="text-xs text-slate-500">{t('assistant.subtitle')}</p>
            </div>
          </div>
          <LanguageSelector />
        </div>

        {/* Messages Feed */}
        <div className="flex-1 space-y-4 overflow-y-auto pr-1">
          {messages.length === 0 && !sendMutation.isPending && (
            <div className="space-y-4 py-6">
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                {t('assistant.suggestedTitle')}
              </p>
              <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                {suggestions.map((q) => (
                  <button
                    key={q}
                    type="button"
                    onClick={() => setInputText(q)}
                    className="rounded-xl border border-slate-300 bg-[#F8FAFC] p-3.5 text-left text-xs font-medium text-slate-700 transition hover:border-[#166534] dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200"
                  >
                    {q}
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((msg: any) => {
            const isUser = msg.role === 'user'
            const s = msg.structured_response
            const safeMsgImage = resolveAssetUrl(msg.image_path)
            return (
              <div key={msg.id} className={`flex ${isUser ? 'justify-end' : 'justify-start'}`}>
                <div
                  className={`max-w-3xl rounded-2xl p-4 text-sm ${
                    isUser
                      ? 'bg-[#166534] text-white dark:bg-[#84CC16] dark:text-slate-950'
                      : 'border border-slate-300 bg-[#F8FAFC] text-slate-900 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-100'
                  }`}
                >
                  {safeMsgImage && (
                    <img
                      src={safeMsgImage}
                      alt="Attached crop"
                      className="mb-2.5 max-h-44 rounded-xl object-cover"
                    />
                  )}
                  <p className="leading-relaxed">{msg.content}</p>

                  {!isUser && s && (
                    <div className="mt-4 space-y-3 border-t border-slate-300 pt-3 text-xs dark:border-slate-800">
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge variant="green">
                          {t('assistant.structuredLabels.crop')}: {s.crop}
                        </Badge>
                        <Badge variant={s.confidence === 'low' ? 'amber' : 'blue'}>
                          {t('assistant.structuredLabels.confidence')}: {s.confidence}
                        </Badge>
                      </div>

                      {s.possible_causes?.length > 0 && (
                        <div>
                          <div className="font-bold text-slate-800 dark:text-slate-200">
                            {t('assistant.structuredLabels.causes')}
                          </div>
                          <ul className="mt-1 list-disc space-y-1 pl-4 text-slate-600 dark:text-slate-300">
                            {s.possible_causes.map((c: string) => (
                              <li key={c}>{c}</li>
                            ))}
                          </ul>
                        </div>
                      )}

                      {s.observations_needed?.length > 0 && (
                        <div className="rounded-xl bg-white p-3 dark:bg-slate-950">
                          <div className="font-bold text-[#166534] dark:text-[#84CC16]">
                            {t('assistant.structuredLabels.observations')}
                          </div>
                          <ul className="mt-1 list-disc space-y-1 pl-4 text-slate-600 dark:text-slate-300">
                            {s.observations_needed.map((o: string) => (
                              <li key={o}>{o}</li>
                            ))}
                          </ul>
                        </div>
                      )}

                      {s.recommendations?.length > 0 && (
                        <div>
                          <div className="font-bold text-slate-800 dark:text-slate-200">
                            {t('assistant.structuredLabels.recommendations')}
                          </div>
                          <ul className="mt-1 list-disc space-y-1 pl-4 text-slate-600 dark:text-slate-300">
                            {s.recommendations.map((r: string) => (
                              <li key={r}>{r}</li>
                            ))}
                          </ul>
                        </div>
                      )}

                      {s.prevention?.length > 0 && (
                        <div>
                          <div className="font-bold text-slate-800 dark:text-slate-200">
                            {t('assistant.structuredLabels.prevention')}
                          </div>
                          <ul className="mt-1 list-disc space-y-1 pl-4 text-slate-600 dark:text-slate-300">
                            {s.prevention.map((p: string) => (
                              <li key={p}>{p}</li>
                            ))}
                          </ul>
                        </div>
                      )}

                      {s.expert_consultation_required && (
                        <div className="flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 p-2.5 text-amber-800 dark:border-amber-900 dark:bg-amber-950/50 dark:text-amber-300">
                          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
                          <span>{t('assistant.structuredLabels.expertRequired')}</span>
                        </div>
                      )}

                      {s.sources?.length > 0 && (
                        <div className="text-[11px] text-slate-500">
                          <strong>{t('assistant.structuredLabels.sources')}:</strong> {s.sources.join(' · ')}
                        </div>
                      )}

                      <div className="flex items-center gap-2 pt-1">
                        <button
                          type="button"
                          onClick={() => handleSpeak(msg)}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-[11px] font-semibold text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                        >
                          {speakingId === msg.id ? (
                            <>
                              <VolumeX className="h-3.5 w-3.5" /> {t('assistant.stopAudio')}
                            </>
                          ) : (
                            <>
                              <Volume2 className="h-3.5 w-3.5" /> {t('assistant.listen')}
                            </>
                          )}
                        </button>
                        <button
                          type="button"
                          onClick={() => handleCopy(msg)}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-[11px] font-semibold text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                        >
                          {copiedId === msg.id ? (
                            <>
                              <Check className="h-3.5 w-3.5 text-emerald-600" /> {t('common.copied')}
                            </>
                          ) : (
                            <>
                              <Copy className="h-3.5 w-3.5" /> {t('common.copy')}
                            </>
                          )}
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              </div>
            )
          })}

          {sendMutation.isPending && (
            <div className="rounded-2xl border border-slate-300 bg-[#F8FAFC] p-3 dark:border-slate-800 dark:bg-slate-900">
              <SpeederLoader label={t('common.loading')} />
            </div>
          )}

          <div ref={bottomRef} />
        </div>

        {/* Input Composer */}
        <div className="mt-4 border-t border-slate-300 pt-4 dark:border-slate-800">
          {voiceError && (
            <div className="mb-2 flex items-center gap-2 rounded-xl border border-amber-200 bg-amber-50 p-2.5 text-xs text-amber-800">
              <AlertTriangle className="h-4 w-4 shrink-0" />
              <span>{voiceError}</span>
            </div>
          )}

          {sendMutation.isError && (
            <div className="mb-2 text-xs font-medium text-red-600">
              {(sendMutation.error as any)?.message || 'Failed to send message.'}
            </div>
          )}

          {attachedFile && (
            <div className="mb-2 flex items-center justify-between rounded-xl border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-900 dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-200">
              <div className="flex items-center gap-2.5">
                {safeAttachedPreview && (
                  <img src={safeAttachedPreview} alt="Attachment preview" className="h-9 w-9 rounded-lg object-cover" />
                )}
                <span>{attachedFile.name}</span>
              </div>
              <button
                type="button"
                aria-label="Remove attached image"
                onClick={() => {
                  setAttachedFile(null)
                  replaceAttachedPreview(null)
                }}
                className="font-bold"
              >
                ×
              </button>
            </div>
          )}

          <form
            onSubmit={(e: React.FormEvent) => {
              e.preventDefault()
              if ((inputText.trim() || attachedFile) && !sendMutation.isPending) {
                sendMutation.mutate()
              }
            }}
            className="space-y-2"
          >
            <Textarea
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault()
                  if ((inputText.trim() || attachedFile) && !sendMutation.isPending) {
                    sendMutation.mutate()
                  }
                }
              }}
              placeholder={t('assistant.placeholder')}
              aria-label={t('assistant.placeholder')}
              rows={3}
              className="min-h-[88px] max-h-48 w-full min-w-0 resize-y whitespace-pre-wrap break-words"
            />

            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <label
                  className="inline-flex h-11 cursor-pointer items-center justify-center rounded-xl border border-slate-300 bg-white px-3 text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300"
                  title={t('assistant.attachImage')}
                >
                  <ImagePlus className="h-4 w-4" aria-hidden="true" />
                  <span className="sr-only">{t('assistant.attachImage')}</span>
                  <input
                    type="file"
                    accept="image/jpeg,image/png,image/webp"
                    className="hidden"
                    onChange={(e) => {
                      const file = e.target.files?.[0] || null
                      setAttachedFile(file)
                      replaceAttachedPreview(file ? URL.createObjectURL(file) : null)
                      e.target.value = ''
                    }}
                  />
                </label>

                <Button
                  type="button"
                  variant={isListening ? 'destructive' : 'outline'}
                  onClick={toggleVoiceInput}
                  className="h-11 gap-1.5"
                >
                  {isListening ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
                  <span className="hidden sm:inline">
                    {isListening ? t('assistant.stopVoice') : t('assistant.voiceInput')}
                  </span>
                </Button>
              </div>

              <Button
                type="submit"
                className="h-11 gap-1.5"
                disabled={(!inputText.trim() && !attachedFile) || sendMutation.isPending}
              >
                <Send className="h-4 w-4" />
                <span>{t('assistant.send')}</span>
              </Button>
            </div>
          </form>
        </div>
      </Card>
    </div>
  )
}
