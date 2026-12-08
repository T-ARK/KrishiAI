import React, { useEffect, useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AlertCircle, Leaf, RefreshCw, ShieldAlert, Upload } from 'lucide-react'
import { Badge, Button, Card, CardHeader, CardTitle, Select, Textarea } from '@/components/ui/primitives'
import { SpeederLoader } from '@/components/ui/SpeederLoader'
import { api, resolveAssetUrl } from '@/lib/api'
import { useI18n } from '@/lib/i18n'
import { COMMON_CROPS } from '@/lib/utils'

const PLANT_PARTS = ['Leaf', 'Stem / Collar', 'Fruit / Pod', 'Root Zone', 'Whole Plant']

export function PlantDoctorPage() {
  const { t, language } = useI18n()
  const queryClient = useQueryClient()

  const [cropName, setCropName] = useState('Black Pepper')
  const [affectedPart, setAffectedPart] = useState('Leaf')
  const [symptomsText, setSymptomsText] = useState('')
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [previewUrl, setPreviewUrl] = useState<string | null>(null)
  const previewUrlRef = useRef<string | null>(null)
  const [uploadPct, setUploadPct] = useState<number>(0)
  const [activeResult, setActiveResult] = useState<any>(null)

  const replacePreviewUrl = (nextUrl: string | null) => {
    if (previewUrlRef.current && previewUrlRef.current !== nextUrl) {
      URL.revokeObjectURL(previewUrlRef.current)
    }
    previewUrlRef.current = nextUrl
    setPreviewUrl(nextUrl)
  }

  useEffect(() => {
    return () => {
      if (previewUrlRef.current) {
        URL.revokeObjectURL(previewUrlRef.current)
        previewUrlRef.current = null
      }
    }
  }, [])

  const historyQuery = useQuery({
    queryKey: ['plant-history'],
    queryFn: () => api.get<any[]>('/api/plant/history'),
  })

  const analyzeMutation = useMutation({
    mutationFn: async () => {
      if (!selectedFile) throw new Error(t('plantDoctor.uploadRequired'))
      setUploadPct(0)
      const fd = new FormData()
      fd.append('crop_name', cropName)
      fd.append('affected_part', affectedPart)
      fd.append('symptoms_text', symptomsText)
      fd.append('language', language)
      fd.append('image', selectedFile)
      return api.uploadWithProgress<any>('/api/plant/analyze', fd, setUploadPct)
    },
    onSuccess: (data) => {
      setActiveResult(data)
      queryClient.invalidateQueries({ queryKey: ['plant-history'] })
    },
  })

  const handleFilePick = (file: File | null) => {
    setSelectedFile(file)
    setUploadPct(0)
    replacePreviewUrl(file ? URL.createObjectURL(file) : null)
  }

  const display = activeResult || historyQuery.data?.[0]
  const displayImageSrc = display ? resolveAssetUrl(display.image_url) : ''
  const safePreviewUrl = resolveAssetUrl(previewUrl)

  return (
    <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
      {/* Left Upload & Context Form */}
      <Card className="lg:col-span-5">
        <CardHeader>
          <div className="flex items-center gap-2.5">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-50 text-[#166534] dark:bg-emerald-950/60 dark:text-[#84CC16]">
              <Leaf className="h-5 w-5" />
            </div>
            <div>
              <CardTitle>{t('plantDoctor.title')}</CardTitle>
              <p className="text-xs text-slate-500">{t('plantDoctor.subtitle')}</p>
            </div>
          </div>
        </CardHeader>

        <form
          onSubmit={(e: React.FormEvent) => {
            e.preventDefault()
            analyzeMutation.mutate()
          }}
          className="space-y-4"
        >
          <div>
            <label className="mb-1.5 block text-xs font-semibold">{t('plantDoctor.uploadLabel')}</label>
            <label className="flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-slate-300 bg-[#F8FAFC] p-5 text-center transition hover:border-[#166534] dark:border-slate-700 dark:bg-slate-900">
              {safePreviewUrl ? (
                <img src={safePreviewUrl} alt="Leaf preview" className="mb-2 h-36 w-36 rounded-xl object-cover" />
              ) : (
                <Upload className="mb-2 h-7 w-7 text-slate-400" />
              )}
              <span className="text-xs font-semibold text-slate-700 dark:text-slate-200">
                {selectedFile ? selectedFile.name : t('dashboard.chooseLeafPhoto')}
              </span>
              <input
                type="file"
                accept="image/jpeg,image/png,image/webp"
                className="hidden"
                onChange={(e) => handleFilePick(e.target.files?.[0] || null)}
              />
            </label>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1.5 block text-xs font-semibold">{t('plantDoctor.cropName')}</label>
              <Select value={cropName} onChange={(e) => setCropName(e.target.value)}>
                {COMMON_CROPS.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <label className="mb-1.5 block text-xs font-semibold">{t('plantDoctor.affectedPart')}</label>
              <Select value={affectedPart} onChange={(e) => setAffectedPart(e.target.value)}>
                {PLANT_PARTS.map((p) => (
                  <option key={p} value={p}>
                    {p}
                  </option>
                ))}
              </Select>
            </div>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-semibold">{t('plantDoctor.symptoms')}</label>
            <Textarea
              value={symptomsText}
              onChange={(e) => setSymptomsText(e.target.value)}
              placeholder={t('plantDoctor.symptoms')}
            />
          </div>

          {analyzeMutation.isPending && (
            <div className="space-y-2 rounded-xl border border-slate-300 bg-[#F8FAFC] p-3 dark:border-slate-800 dark:bg-slate-900">
              <div className="flex items-center justify-between text-xs font-semibold">
                <span>{uploadPct < 100 ? t('plantDoctor.uploading') : t('plantDoctor.analyzing')}</span>
                <span>{uploadPct}%</span>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
                <div
                  className="h-full rounded-full bg-[#166534] transition-all duration-200 dark:bg-[#84CC16]"
                  style={{ width: `${uploadPct}%` }}
                />
              </div>
            </div>
          )}

          {analyzeMutation.isError && (
            <div className="flex items-center justify-between rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-700">
              <span className="flex items-center gap-1.5">
                <AlertCircle className="h-4 w-4" />
                {(analyzeMutation.error as any)?.message || 'Upload failed'}
              </span>
              <Button type="button" size="sm" variant="outline" onClick={() => analyzeMutation.mutate()}>
                <RefreshCw className="h-3.5 w-3.5" /> {t('common.retry')}
              </Button>
            </div>
          )}

          <Button type="submit" size="lg" className="w-full" disabled={!selectedFile || analyzeMutation.isPending}>
            {analyzeMutation.isPending ? t('plantDoctor.analyzing') : t('plantDoctor.analyzeBtn')}
          </Button>
        </form>
      </Card>

      {/* Right Result Panel */}
      <Card className="lg:col-span-7">
        {analyzeMutation.isPending ? (
          <SpeederLoader label={t('plantDoctor.analyzing')} />
        ) : !display ? (
          <div className="flex h-full min-h-[320px] flex-col items-center justify-center text-center text-slate-500">
            <Leaf className="mb-3 h-10 w-10 text-slate-300" />
            <p className="text-sm font-medium">{t('plantDoctor.subtitle')}</p>
          </div>
        ) : (
          <div className="space-y-5">
            <div className="flex flex-col gap-4 sm:flex-row sm:items-start">
              {displayImageSrc && (
                <img
                  src={displayImageSrc}
                  alt={display.crop_name}
                  className="h-32 w-32 shrink-0 rounded-2xl border border-slate-300 object-cover dark:border-slate-700"
                />
              )}
              <div className="space-y-2">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge variant="green">{display.crop_name}</Badge>
                  <Badge variant="outline">{display.affected_part}</Badge>
                  <Badge variant={display.confidence_level === 'low' ? 'amber' : 'blue'}>
                    {t('plantDoctor.confidence')}: {display.confidence_level} ({Math.round(display.confidence_score * 100)}%)
                  </Badge>
                </div>
                <h2 className="font-display text-xl font-bold text-slate-900 dark:text-white">
                  {display.possible_condition}
                </h2>
                <p className="text-xs text-slate-500">Engine: {display.analysis_mode}</p>
              </div>
            </div>

            {display.visual_metrics && (
              <div>
                <h3 className="mb-2 text-xs font-bold uppercase tracking-wider text-slate-500">
                  {t('plantDoctor.visualMetrics')}
                </h3>
                <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3">
                  <div className="rounded-xl border border-slate-300 bg-[#F8FAFC] p-3 text-xs dark:border-slate-800 dark:bg-slate-900">
                    <span className="text-slate-500">{t('plantDoctor.healthyGreen')}</span>
                    <div className="mt-1 text-base font-bold text-[#166534] dark:text-[#84CC16]">
                      {display.visual_metrics.green_chlorophyll_pct}%
                    </div>
                  </div>
                  <div className="rounded-xl border border-slate-300 bg-[#F8FAFC] p-3 text-xs dark:border-slate-800 dark:bg-slate-900">
                    <span className="text-slate-500">{t('plantDoctor.yellowChlorosis')}</span>
                    <div className="mt-1 text-base font-bold text-amber-600">
                      {display.visual_metrics.yellow_chlorosis_pct}%
                    </div>
                  </div>
                  <div className="rounded-xl border border-slate-300 bg-[#F8FAFC] p-3 text-xs dark:border-slate-800 dark:bg-slate-900">
                    <span className="text-slate-500">{t('plantDoctor.brownNecrosis')}</span>
                    <div className="mt-1 text-base font-bold text-orange-700 dark:text-orange-400">
                      {display.visual_metrics.brown_lesion_pct}%
                    </div>
                  </div>
                  <div className="rounded-xl border border-slate-300 bg-[#F8FAFC] p-3 text-xs dark:border-slate-800 dark:bg-slate-900">
                    <span className="text-slate-500">{t('plantDoctor.spotClusters')}</span>
                    <div className="mt-1 text-base font-bold">
                      {display.visual_metrics.detected_spot_clusters}
                    </div>
                  </div>
                  <div className="rounded-xl border border-slate-300 bg-[#F8FAFC] p-3 text-xs dark:border-slate-800 dark:bg-slate-900">
                    <span className="text-slate-500">{t('plantDoctor.wiltingIndex')}</span>
                    <div className="mt-1 text-base font-bold">
                      {display.visual_metrics.wilting_texture_index ?? 0}
                    </div>
                  </div>
                  <div className="rounded-xl border border-slate-300 bg-[#F8FAFC] p-3 text-xs dark:border-slate-800 dark:bg-slate-900">
                    <span className="text-slate-500">{t('plantDoctor.pestIndicators')}</span>
                    <div className="mt-1 text-base font-bold">
                      {display.visual_metrics.pest_damage_indicators ?? 0}
                    </div>
                  </div>
                </div>
              </div>
            )}

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div className="rounded-xl border border-slate-300 bg-[#F8FAFC] p-4 text-xs dark:border-slate-800 dark:bg-slate-900">
                <h3 className="mb-2 font-bold text-slate-900 dark:text-white">{t('plantDoctor.detectedSymptoms')}</h3>
                <ul className="list-disc space-y-1 pl-4 text-slate-600 dark:text-slate-300">
                  {display.detected_symptoms?.map((s: string) => <li key={s}>{s}</li>)}
                </ul>
              </div>
              <div className="rounded-xl border border-slate-300 bg-[#F8FAFC] p-4 text-xs dark:border-slate-800 dark:bg-slate-900">
                <h3 className="mb-2 font-bold text-slate-900 dark:text-white">{t('plantDoctor.possibleCauses')}</h3>
                <ul className="list-disc space-y-1 pl-4 text-slate-600 dark:text-slate-300">
                  {display.possible_causes?.map((c: string) => <li key={c}>{c}</li>)}
                </ul>
              </div>
              <div className="rounded-xl border border-slate-300 bg-[#F8FAFC] p-4 text-xs dark:border-slate-800 dark:bg-slate-900">
                <h3 className="mb-2 font-bold text-slate-900 dark:text-white">{t('plantDoctor.nextSteps')}</h3>
                <ul className="list-disc space-y-1 pl-4 text-slate-600 dark:text-slate-300">
                  {display.recommended_next_steps?.map((r: string) => <li key={r}>{r}</li>)}
                </ul>
              </div>
              <div className="rounded-xl border border-slate-300 bg-[#F8FAFC] p-4 text-xs dark:border-slate-800 dark:bg-slate-900">
                <h3 className="mb-2 font-bold text-slate-900 dark:text-white">{t('plantDoctor.prevention')}</h3>
                <ul className="list-disc space-y-1 pl-4 text-slate-600 dark:text-slate-300">
                  {display.prevention_guidance?.map((p: string) => <li key={p}>{p}</li>)}
                </ul>
              </div>
            </div>

            <div className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-900 dark:border-amber-900 dark:bg-amber-950/50 dark:text-amber-200">
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{display.expert_consultation_warning}</span>
            </div>
          </div>
        )}
      </Card>

      {/* Bottom History */}
      <Card className="lg:col-span-12">
        <CardHeader>
          <CardTitle>{t('plantDoctor.historyTitle')}</CardTitle>
        </CardHeader>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {(historyQuery.data || []).map((item) => {
            const itemImageSrc = resolveAssetUrl(item.image_url)
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setActiveResult(item)}
                className="flex items-center gap-3 rounded-xl border border-slate-300 bg-[#F8FAFC] p-3 text-left transition hover:border-[#166534] dark:border-slate-800 dark:bg-slate-900"
              >
                {itemImageSrc && (
                  <img
                    src={itemImageSrc}
                    alt={item.crop_name}
                    className="h-14 w-14 shrink-0 rounded-lg object-cover"
                  />
                )}
                <div className="min-w-0">
                  <div className="truncate text-xs font-bold">{item.crop_name}</div>
                  <div className="truncate text-[11px] text-slate-500">{item.possible_condition}</div>
                  <div className="mt-1 text-[10px] text-slate-400">
                    {new Date(item.created_at).toLocaleDateString()}
                  </div>
                </div>
              </button>
            )
          })}
        </div>
      </Card>
    </div>
  )
}
