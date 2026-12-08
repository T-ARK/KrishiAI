import React, { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { AlertTriangle, FlaskConical } from 'lucide-react'
import { Badge, Button, Card, CardHeader, CardTitle, Input, Select } from '@/components/ui/primitives'
import { SpeederLoader } from '@/components/ui/SpeederLoader'
import { api } from '@/lib/api'
import { useI18n } from '@/lib/i18n'
import { COMMON_CROPS, SOIL_TYPES } from '@/lib/utils'

export function SoilAdvisorPage() {
  const { t, language } = useI18n()
  const queryClient = useQueryClient()

  const [soilType, setSoilType] = useState('Laterite')
  const [cropTarget, setCropTarget] = useState('Black Pepper')
  const [soilPh, setSoilPh] = useState('')
  const [nitrogen, setNitrogen] = useState('')
  const [phosphorus, setPhosphorus] = useState('')
  const [potassium, setPotassium] = useState('')
  const [organicCarbon, setOrganicCarbon] = useState('')
  const [latest, setLatest] = useState<any>(null)

  const historyQuery = useQuery({
    queryKey: ['soil-history'],
    queryFn: () => api.get<any[]>('/api/soil/history'),
  })

  const analyzeMutation = useMutation({
    mutationFn: () =>
      api.post<any>('/api/soil/analyze', {
        soil_type: soilType,
        crop_target: cropTarget || null,
        soil_ph: soilPh ? Number(soilPh) : null,
        nitrogen_kg_ha: nitrogen ? Number(nitrogen) : null,
        phosphorus_kg_ha: phosphorus ? Number(phosphorus) : null,
        potassium_kg_ha: potassium ? Number(potassium) : null,
        organic_carbon_pct: organicCarbon ? Number(organicCarbon) : null,
        language,
      }),
    onSuccess: (data) => {
      setLatest(data)
      queryClient.invalidateQueries({ queryKey: ['soil-history'] })
    },
  })

  const display = latest || historyQuery.data?.[0]
  const npkChartData = display
    ? [
        { nutrient: 'N (kg/ha)', value: display.nitrogen_kg_ha ?? 0, idealMin: 280 },
        { nutrient: 'P (kg/ha)', value: display.phosphorus_kg_ha ?? 0, idealMin: 10 },
        { nutrient: 'K (kg/ha)', value: display.potassium_kg_ha ?? 0, idealMin: 108 },
      ]
    : []

  return (
    <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
      <Card className="lg:col-span-5">
        <CardHeader>
          <div className="flex items-center gap-2.5">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-50 text-[#166534] dark:bg-emerald-950/60 dark:text-[#84CC16]">
              <FlaskConical className="h-5 w-5" />
            </div>
            <div>
              <CardTitle>{t('soilAdvisor.title')}</CardTitle>
              <p className="text-xs text-slate-500">{t('soilAdvisor.subtitle')}</p>
            </div>
          </div>
        </CardHeader>

        <form
          onSubmit={(e: React.FormEvent) => {
            e.preventDefault()
            analyzeMutation.mutate()
          }}
          className="space-y-3.5"
        >
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold">{t('dashboard.soilType')}</label>
              <Select value={soilType} onChange={(e) => setSoilType(e.target.value)}>
                {SOIL_TYPES.map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">{t('soilAdvisor.cropTarget')}</label>
              <Select value={cropTarget} onChange={(e) => setCropTarget(e.target.value)}>
                <option value="">{t('common.general')}</option>
                {COMMON_CROPS.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </Select>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold">{t('soilAdvisor.ph')}</label>
              <Input
                type="number"
                step="0.1"
                min="3"
                max="10.5"
                placeholder="e.g., 6.4"
                value={soilPh}
                onChange={(e) => setSoilPh(e.target.value)}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">{t('soilAdvisor.organicCarbon')}</label>
              <Input
                type="number"
                step="0.05"
                min="0"
                max="15"
                placeholder="e.g., 0.65"
                value={organicCarbon}
                onChange={(e) => setOrganicCarbon(e.target.value)}
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs font-semibold">{t('soilAdvisor.nitrogen')}</label>
              <Input type="number" step="1" placeholder="kg/ha" value={nitrogen} onChange={(e) => setNitrogen(e.target.value)} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">{t('soilAdvisor.phosphorus')}</label>
              <Input type="number" step="1" placeholder="kg/ha" value={phosphorus} onChange={(e) => setPhosphorus(e.target.value)} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">{t('soilAdvisor.potassium')}</label>
              <Input type="number" step="1" placeholder="kg/ha" value={potassium} onChange={(e) => setPotassium(e.target.value)} />
            </div>
          </div>

          <p className="text-[11px] text-slate-500">{t('soilAdvisor.blankHint')}</p>

          {analyzeMutation.isError && (
            <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-700 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300">
              {(analyzeMutation.error as any)?.message || 'Soil analysis failed.'}
            </div>
          )}

          <Button type="submit" size="lg" className="w-full" disabled={analyzeMutation.isPending}>
            {analyzeMutation.isPending ? t('common.loading') : t('soilAdvisor.analyzeBtn')}
          </Button>
        </form>
      </Card>

      <Card className="lg:col-span-7">
        {analyzeMutation.isPending ? (
          <SpeederLoader label={t('common.loading')} />
        ) : !display ? (
          <div className="flex h-full min-h-[280px] flex-col items-center justify-center text-center text-slate-500">
            <FlaskConical className="mb-3 h-10 w-10 text-slate-300" />
            <p className="text-sm">{t('soilAdvisor.subtitle')}</p>
          </div>
        ) : (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <div className="text-xs font-semibold text-slate-500">{t('soilAdvisor.soilCondition')}</div>
                <h2 className="font-display text-xl font-bold">{display.soil_condition}</h2>
              </div>
              {display.soil_test_required ? (
                <Badge variant="amber">{t('soilAdvisor.labRequired')}</Badge>
              ) : (
                <Badge variant="green">{t('soilAdvisor.labAssessed')}</Badge>
              )}
            </div>

            {display.soil_test_required && (
              <div className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-900 dark:border-amber-900 dark:bg-amber-950/50 dark:text-amber-200">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{t('soilAdvisor.soilTestWarning')}</span>
              </div>
            )}

            {(display.nitrogen_kg_ha !== null || display.phosphorus_kg_ha !== null || display.potassium_kg_ha !== null) && (
              <div className="h-44 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={npkChartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="nutrient" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="value" name="Your Soil" fill="#166534" radius={[6, 6, 0, 0]} />
                    <Bar dataKey="idealMin" name="Medium Band Min" fill="#84CC16" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}

            {display.deficiencies?.length > 0 && (
              <div className="rounded-xl border border-slate-300 bg-[#F8FAFC] p-4 text-xs dark:border-slate-800 dark:bg-slate-900">
                <h3 className="mb-2 font-bold text-slate-900 dark:text-white">{t('soilAdvisor.deficiencies')}</h3>
                <ul className="list-disc space-y-1 pl-4 text-slate-600 dark:text-slate-300">
                  {display.deficiencies.map((d: string) => (
                    <li key={d}>{d}</li>
                  ))}
                </ul>
              </div>
            )}

            <div className="rounded-xl border border-emerald-200/80 bg-emerald-50/50 p-4 text-xs dark:border-emerald-900 dark:bg-emerald-950/30">
              <h3 className="mb-2 font-bold text-[#14532D] dark:text-[#84CC16]">{t('soilAdvisor.guidance')}</h3>
              <ul className="list-disc space-y-1.5 pl-4 text-slate-700 dark:text-slate-200">
                {display.guidance?.map((g: string) => (
                  <li key={g}>{g}</li>
                ))}
              </ul>
            </div>
          </div>
        )}
      </Card>

      <Card className="lg:col-span-12">
        <CardHeader>
          <CardTitle>{t('soilAdvisor.historyTitle')}</CardTitle>
        </CardHeader>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          {(historyQuery.data || []).slice(0, 6).map((rec) => (
            <button
              key={rec.id}
              type="button"
              onClick={() => setLatest(rec)}
              className="rounded-xl border border-slate-300 bg-[#F8FAFC] p-3 text-left text-xs transition hover:border-[#166534] dark:border-slate-800 dark:bg-slate-900"
            >
              <div className="font-bold">{rec.soil_condition}</div>
              <div className="mt-1 text-slate-500">
                {rec.soil_test_required ? 'Lab Test Needed' : `pH ${rec.soil_ph ?? '—'} · N:${rec.nitrogen_kg_ha ?? '—'}`}
              </div>
              <div className="mt-1 text-[10px] text-slate-400">
                {new Date(rec.created_at).toLocaleDateString()}
              </div>
            </button>
          ))}
        </div>
      </Card>
    </div>
  )
}
