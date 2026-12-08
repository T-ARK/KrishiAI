import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  AlertTriangle,
  ArrowUpRight,
  Bell,
  Bot,
  Calendar,
  Check,
  CloudRain,
  CloudSun,
  Droplets,
  FlaskConical,
  Leaf,
  MapPin,
  Sprout,
  Store,
  Tractor,
  Upload,
  Wind,
} from 'lucide-react'
import { Badge, Button, Card, CardHeader, CardTitle, Input, Select, Skeleton } from '@/components/ui/primitives'
import { api, resolveAssetUrl } from '@/lib/api'
import { useI18n } from '@/lib/i18n'
import { COMMON_CROPS, getCurrentIndianSeason, getGreetingKey } from '@/lib/utils'

export function DashboardPage() {
  const { t, tArray, language } = useI18n()
  const navigate = useNavigate()
  const queryClient = useQueryClient()

  const [quickCrop, setQuickCrop] = useState('Black Pepper')
  const [quickSymptoms, setQuickSymptoms] = useState('Yellowing on lower leaves')
  const [quickFile, setQuickFile] = useState<File | null>(null)
  const [quickResult, setQuickResult] = useState<any>(null)
  const [quickErr, setQuickErr] = useState<string | null>(null)
  const [quickQuestion, setQuickQuestion] = useState('')

  const overviewQuery = useQuery({
    queryKey: ['dashboard-overview'],
    queryFn: () => api.get<any>('/api/dashboard/overview'),
  })

  const weatherQuery = useQuery({
    queryKey: ['weather-forecast', language],
    queryFn: () => api.get<any>(`/api/weather/forecast?language=${encodeURIComponent(language)}`),
  })

  const alertsQuery = useQuery({
    queryKey: ['alerts'],
    queryFn: () => api.get<any[]>('/api/alerts'),
  })

  const marketQuery = useQuery({
    queryKey: ['market-dashboard'],
    queryFn: () => api.get<any>('/api/market/prices'),
  })

  const overview = overviewQuery.data

  const cropRecQuery = useQuery({
    queryKey: [
      'dashboard-crop-rec',
      overview?.state,
      overview?.district,
      overview?.soil_type,
      overview?.current_season,
      language,
    ],
    enabled: Boolean(overview),
    queryFn: () =>
      api.post<any>('/api/crops/recommend', {
        state: overview.state,
        district: overview.district,
        soil_type: overview.soil_type || 'Loamy',
        season: overview.current_season || getCurrentIndianSeason(),
        irrigation_availability: overview.irrigation_type || 'Moderate',
        farm_size_acres: overview.total_farm_area_acres || 2,
        temperature_c: weatherQuery.data?.temperature_c ?? undefined,
        language,
      }),
  })

  const markReadMutation = useMutation({
    mutationFn: (id: number) => api.put(`/api/alerts/${id}/read`),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['alerts'] }),
  })

  const quickPlantMutation = useMutation({
    mutationFn: async () => {
      if (!quickFile) throw new Error(t('plantDoctor.uploadRequired'))
      const fd = new FormData()
      fd.append('crop_name', quickCrop)
      fd.append('affected_part', 'Leaf')
      fd.append('symptoms_text', quickSymptoms)
      fd.append('language', language)
      fd.append('image', quickFile)
      return api.post<any>('/api/plant/analyze', fd)
    },
    onSuccess: (data) => {
      setQuickErr(null)
      setQuickResult(data)
    },
    onError: (err: any) => setQuickErr(err?.message || 'Analysis failed.'),
  })

  const greetingText = t(`dashboard.${getGreetingKey()}`)
  const wx = weatherQuery.data
  const alerts = alertsQuery.data || []
  const market = marketQuery.data
  const topCrops = cropRecQuery.data?.recommendations?.slice(0, 3) || []
  const quickResultImageSrc = resolveAssetUrl(quickResult?.image_url)

  return (
    <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
      {/* A. WELCOME / FARMER PROFILE (12 cols) */}
      <Card className="bg-gradient-to-r from-[#14532D] via-[#166534] to-[#1e7a41] text-white lg:col-span-12">
        <div className="flex flex-col justify-between gap-5 md:flex-row md:items-center">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2 text-xs font-medium text-emerald-100">
              <span className="inline-flex items-center gap-1 rounded-full bg-white/15 px-2.5 py-1">
                <MapPin className="h-3.5 w-3.5" />
                {overview ? `${overview.district}, ${overview.state}` : '...'}
              </span>
              <span className="inline-flex items-center gap-1 rounded-full bg-white/15 px-2.5 py-1">
                <Calendar className="h-3.5 w-3.5" />
                {overview?.today_date || new Date().toISOString().slice(0, 10)}
              </span>
              <span className="inline-flex items-center gap-1 rounded-full bg-[#FACC15] px-2.5 py-1 font-semibold text-slate-950">
                <Sprout className="h-3.5 w-3.5" />
                {t('dashboard.season')}: {overview?.current_season || getCurrentIndianSeason()}
              </span>
            </div>
            <h1 className="font-display text-2xl font-extrabold tracking-tight sm:text-3xl">
              {greetingText}, {overview?.farmer_name || t('dashboard.farmerFallback')}
            </h1>
          </div>

          <div className="flex flex-wrap gap-2.5">
            <Link to="/assistant">
              <Button variant="accent" size="sm" className="gap-1.5">
                <Bot className="h-4 w-4" />
                {t('dashboard.askAi')}
              </Button>
            </Link>
            <Link to="/plant-doctor">
              <Button
                variant="outline"
                size="sm"
                className="border-white/30 bg-white/10 text-white hover:bg-white/20"
              >
                <Leaf className="h-4 w-4" />
                {t('dashboard.scanPlant')}
              </Button>
            </Link>
            <Link to="/soil-advisor">
              <Button
                variant="outline"
                size="sm"
                className="border-white/30 bg-white/10 text-white hover:bg-white/20"
              >
                <FlaskConical className="h-4 w-4" />
                {t('dashboard.checkSoil')}
              </Button>
            </Link>
          </div>
        </div>
      </Card>

      {/* B. WEATHER CARD (5 cols) */}
      <Card className="lg:col-span-5">
        <CardHeader>
          <div className="flex items-center gap-2">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-sky-50 text-sky-600 dark:bg-sky-950/60 dark:text-sky-300">
              <CloudSun className="h-5 w-5" />
            </div>
            <div>
              <CardTitle>{t('dashboard.weatherTitle')}</CardTitle>
              <p className="text-xs text-slate-500">{wx?.source || 'Open-Meteo API'}</p>
            </div>
          </div>
          <Link to="/weather" className="text-xs font-semibold text-[#166534] hover:underline dark:text-[#84CC16]">
            {t('common.viewAll')} →
          </Link>
        </CardHeader>

        {weatherQuery.isLoading ? (
          <div className="space-y-3">
            <Skeleton className="h-16 w-full" />
            <Skeleton className="h-24 w-full" />
          </div>
        ) : wx?.available ? (
          <div className="space-y-4">
            <div className="flex items-center justify-between rounded-2xl bg-[#F8FAFC] p-4 dark:bg-slate-900">
              <div>
                <div className="font-display text-3xl font-extrabold text-slate-900 dark:text-white">
                  {wx.temperature_c}°C
                </div>
                <div className="text-xs font-medium text-slate-500">{wx.condition}</div>
              </div>
              <div className="grid grid-cols-3 gap-3 text-center text-xs">
                <div>
                  <Droplets className="mx-auto mb-1 h-4 w-4 text-sky-500" />
                  <span className="font-bold">{wx.humidity_pct}%</span>
                  <div className="text-[10px] text-slate-500">{t('dashboard.humidity')}</div>
                </div>
                <div>
                  <CloudRain className="mx-auto mb-1 h-4 w-4 text-indigo-500" />
                  <span className="font-bold">{wx.rain_probability_pct}%</span>
                  <div className="text-[10px] text-slate-500">{t('dashboard.rainChance')}</div>
                </div>
                <div>
                  <Wind className="mx-auto mb-1 h-4 w-4 text-emerald-600" />
                  <span className="font-bold">{wx.wind_speed_kmh}</span>
                  <div className="text-[10px] text-slate-500">km/h</div>
                </div>
              </div>
            </div>

            {wx.forecast?.length > 0 && (
              <div className="grid grid-cols-5 gap-1.5">
                {wx.forecast.map((d: any) => (
                  <div
                    key={d.date}
                    className="rounded-xl border border-slate-300 bg-white p-2 text-center dark:border-slate-800 dark:bg-slate-900"
                  >
                    <div className="text-[10px] font-semibold text-slate-500">{d.date.slice(5)}</div>
                    <div className="mt-1 text-xs font-bold">{d.temp_max_c}°</div>
                    <div className="text-[10px] text-sky-600 dark:text-sky-400">{d.rain_probability_pct}%</div>
                  </div>
                ))}
              </div>
            )}

            {(wx.soil_temperature_c != null || wx.soil_moisture_m3_m3 != null) && (
              <div className="grid grid-cols-3 gap-2 rounded-xl border border-slate-300 bg-[#F8FAFC] p-2.5 text-center text-[11px] dark:border-slate-800 dark:bg-slate-900">
                <div>
                  <span className="text-slate-500">{t('weather.soilTemp')}</span>
                  <div className="font-bold text-slate-900 dark:text-white">
                    {wx.soil_temperature_c != null ? `${wx.soil_temperature_c}°C` : '—'}
                  </div>
                </div>
                <div>
                  <span className="text-slate-500">{t('weather.soilMoisture')}</span>
                  <div className="font-bold text-slate-900 dark:text-white">
                    {wx.soil_moisture_m3_m3 != null
                      ? `${Math.round(wx.soil_moisture_m3_m3 * 100)}%`
                      : '—'}
                  </div>
                </div>
                <div>
                  <span className="text-slate-500">ET₀</span>
                  <div className="font-bold text-slate-900 dark:text-white">
                    {wx.evapotranspiration_mm != null ? `${wx.evapotranspiration_mm} mm` : '—'}
                  </div>
                </div>
              </div>
            )}

            {wx.advisory_notes?.[0] && (
              <div className="rounded-xl border border-emerald-200/80 bg-emerald-50/70 p-3 text-xs leading-relaxed text-[#14532D] dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-200">
                <strong className="block font-semibold">{t('dashboard.weatherAdvisory')}:</strong>
                {wx.advisory_notes[0]}
              </div>
            )}
          </div>
        ) : (
          <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-800 dark:border-amber-900 dark:bg-amber-950/40 dark:text-amber-300">
            {wx?.error_message || t('dashboard.weatherUnavailable')}
          </div>
        )}
      </Card>

      {/* C. FARM OVERVIEW CARD (7 cols) */}
      <Card className="lg:col-span-7">
        <CardHeader>
          <div className="flex items-center gap-2">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-50 text-[#166534] dark:bg-emerald-950/60 dark:text-[#84CC16]">
              <Tractor className="h-5 w-5" />
            </div>
            <div>
              <CardTitle>{t('dashboard.farmOverview')}</CardTitle>
              <p className="text-xs text-slate-500">
                {overview?.farms_count || 0} {t('dashboard.registeredParcels')} · {overview?.active_crops_count || 0}{' '}
                {t('dashboard.activeCrops')}
              </p>
            </div>
          </div>
          <Link to="/farms" className="text-xs font-semibold text-[#166534] hover:underline dark:text-[#84CC16]">
            {t('common.viewAll')} →
          </Link>
        </CardHeader>

        {overviewQuery.isLoading ? (
          <Skeleton className="h-44 w-full" />
        ) : (
          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="rounded-xl border border-slate-300 bg-[#F8FAFC] p-3 dark:border-slate-800 dark:bg-slate-900">
                <div className="text-[11px] text-slate-500">{t('dashboard.totalArea')}</div>
                <div className="mt-1 text-lg font-bold">
                  {overview?.total_farm_area_acres ?? 0}{' '}
                  <span className="text-xs font-medium">{t('common.acres')}</span>
                </div>
              </div>
              <div className="rounded-xl border border-slate-300 bg-[#F8FAFC] p-3 dark:border-slate-800 dark:bg-slate-900">
                <div className="text-[11px] text-slate-500">{t('dashboard.soilType')}</div>
                <div className="mt-1 truncate text-base font-bold">{overview?.soil_type || '—'}</div>
              </div>
              <div className="rounded-xl border border-slate-300 bg-[#F8FAFC] p-3 dark:border-slate-800 dark:bg-slate-900">
                <div className="text-[11px] text-slate-500">{t('dashboard.irrigation')}</div>
                <div className="mt-1 truncate text-base font-bold">{overview?.irrigation_type || '—'}</div>
              </div>
              <div className="rounded-xl border border-slate-300 bg-[#F8FAFC] p-3 dark:border-slate-800 dark:bg-slate-900">
                <div className="text-[11px] text-slate-500">{t('dashboard.activeActivities')}</div>
                <div className="mt-1 text-lg font-bold">{overview?.recent_activities?.length || 0}</div>
              </div>
            </div>

            <div>
              <div className="mb-2 text-xs font-semibold text-slate-500">{t('dashboard.mainCrops')}</div>
              <div className="flex flex-wrap gap-2">
                {(overview?.main_crops || []).map((c: string) => (
                  <Badge key={c} variant="green">
                    {c}
                  </Badge>
                ))}
              </div>
            </div>
          </div>
        )}
      </Card>

      {/* D. AI PLANT DOCTOR CARD (5 cols) */}
      <Card className="lg:col-span-5">
        <CardHeader>
          <div className="flex items-center gap-2">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-lime-100 text-[#14532D] dark:bg-lime-950/60 dark:text-[#84CC16]">
              <Leaf className="h-5 w-5" />
            </div>
            <div>
              <CardTitle>{t('dashboard.plantDoctor')}</CardTitle>
              <p className="text-xs text-slate-500">OpenCV + Vision Screening</p>
            </div>
          </div>
          <Link to="/plant-doctor" className="text-xs font-semibold text-[#166534] hover:underline dark:text-[#84CC16]">
            {t('common.viewAll')} →
          </Link>
        </CardHeader>

        <div className="space-y-3">
          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
            <Select value={quickCrop} onChange={(e) => setQuickCrop(e.target.value)}>
              {COMMON_CROPS.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </Select>
            <Input
              value={quickSymptoms}
              onChange={(e) => setQuickSymptoms(e.target.value)}
              placeholder={t('plantDoctor.symptoms')}
            />
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl border border-dashed border-slate-300 bg-[#F8FAFC] px-3 py-2 text-xs font-semibold text-slate-700 hover:border-[#166534] dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200">
              <Upload className="h-3.5 w-3.5" />
              <span>{quickFile ? quickFile.name : t('dashboard.chooseLeafPhoto')}</span>
              <input
                type="file"
                accept="image/jpeg,image/png,image/webp"
                className="hidden"
                onChange={(e) => setQuickFile(e.target.files?.[0] || null)}
              />
            </label>
            <Button
              type="button"
              size="sm"
              disabled={!quickFile || quickPlantMutation.isPending}
              onClick={() => quickPlantMutation.mutate()}
            >
              {quickPlantMutation.isPending ? t('plantDoctor.analyzing') : t('dashboard.screenBtn')}
            </Button>
          </div>

          {quickErr && <p className="text-xs font-medium text-red-600">{quickErr}</p>}

          {quickResult && (
            <div className="rounded-xl border border-slate-300 bg-[#F8FAFC] p-3 text-xs dark:border-slate-800 dark:bg-slate-900">
              <div className="flex items-center justify-between gap-2">
                <strong className="text-slate-900 dark:text-white">{quickResult.possible_condition}</strong>
                <Badge variant="amber">{quickResult.confidence_level}</Badge>
              </div>
              <p className="mt-1 text-slate-600 dark:text-slate-300">{quickResult.recommended_next_steps?.[0]}</p>
              <p className="mt-1.5 text-[11px] text-amber-700 dark:text-amber-300">
                {quickResult.expert_consultation_warning}
              </p>
              {quickResultImageSrc && (
                <img
                  src={quickResultImageSrc}
                  alt="Uploaded leaf"
                  className="mt-2 h-20 w-20 rounded-lg object-cover"
                />
              )}
            </div>
          )}
        </div>
      </Card>

      {/* E. CROP RECOMMENDATION CARD (7 cols) */}
      <Card className="lg:col-span-7">
        <CardHeader>
          <div className="flex items-center gap-2">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-50 text-[#166534] dark:bg-emerald-950/60 dark:text-[#84CC16]">
              <Sprout className="h-5 w-5" />
            </div>
            <div>
              <CardTitle>{t('dashboard.cropRecommendation')}</CardTitle>
              <p className="text-xs text-slate-500">
                {overview ? `${overview.district} · ${overview.soil_type} · ${overview.current_season}` : ''}
              </p>
            </div>
          </div>
          <Link to="/crop-advisor" className="text-xs font-semibold text-[#166534] hover:underline dark:text-[#84CC16]">
            {t('common.viewAll')} →
          </Link>
        </CardHeader>

        {cropRecQuery.isLoading ? (
          <Skeleton className="h-44 w-full" />
        ) : (
          <div className="space-y-3">
            {topCrops.map((crop: any) => (
              <div
                key={crop.crop_name}
                className="rounded-xl border border-slate-300 bg-[#F8FAFC] p-3.5 dark:border-slate-800 dark:bg-slate-900"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-bold text-slate-900 dark:text-white">{crop.crop_name}</span>
                  <Badge variant="green">
                    {crop.suitability_score}% {t('dashboard.fitSuffix')}
                  </Badge>
                </div>
                <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
                  <div
                    className="h-full rounded-full bg-[#166534] dark:bg-[#84CC16]"
                    style={{ width: `${Math.min(crop.suitability_score, 100)}%` }}
                  />
                </div>
                <p className="mt-2 text-xs text-slate-600 dark:text-slate-300">{crop.explanation}</p>
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* F. MARKET INTELLIGENCE CARD (6 cols) */}
      <Card className="lg:col-span-6">
        <CardHeader>
          <div className="flex items-center gap-2">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-amber-50 text-amber-700 dark:bg-amber-950/60 dark:text-amber-300">
              <Store className="h-5 w-5" />
            </div>
            <div>
              <CardTitle>{t('dashboard.marketIntelligence')}</CardTitle>
              <p className="text-xs text-slate-500">
                {market?.source_label || 'AGMARKNET'} ·{' '}
                {market?.last_updated ? new Date(market.last_updated).toLocaleDateString() : ''}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            {market?.is_demo_data ? (
              <Badge variant="amber">{t('common.benchmarkBadge')}</Badge>
            ) : (
              <Badge variant="green">{t('common.liveBadge')}</Badge>
            )}
            <Link to="/market" className="text-xs font-semibold text-[#166534] hover:underline dark:text-[#84CC16]">
              →
            </Link>
          </div>
        </CardHeader>

        {marketQuery.isLoading ? (
          <Skeleton className="h-40 w-full" />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-300 text-slate-500 dark:border-slate-800">
                  <th className="pb-2 font-semibold">{t('market.commodity')}</th>
                  <th className="pb-2 font-semibold">{t('market.marketName')}</th>
                  <th className="pb-2 font-semibold">{t('market.modalPrice')}</th>
                  <th className="pb-2 font-semibold">{t('market.date')}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {(market?.items || []).slice(0, 5).map((item: any) => (
                  <tr key={item.id}>
                    <td className="py-2.5 font-semibold text-slate-900 dark:text-white">{item.commodity}</td>
                    <td className="py-2.5 text-slate-600 dark:text-slate-300">
                      {item.market}, {item.state}
                    </td>
                    <td className="py-2.5 font-bold text-[#166534] dark:text-[#84CC16]">
                      ₹{item.modal_price}{' '}
                      <span className="font-normal text-slate-400">/{item.unit.split('/')[1] || 'Q'}</span>
                    </td>
                    <td className="py-2.5 text-slate-500">{item.price_date}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* G. AI FARMING ASSISTANT QUICK CARD (6 cols) */}
      <Card className="flex flex-col justify-between lg:col-span-6">
        <div>
          <CardHeader>
            <div className="flex items-center gap-2">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-50 text-[#166534] dark:bg-emerald-950/60 dark:text-[#84CC16]">
                <Bot className="h-5 w-5" />
              </div>
              <div>
                <CardTitle>{t('dashboard.assistantQuick')}</CardTitle>
                <p className="text-xs text-slate-500">Multilingual RAG · Voice Enabled</p>
              </div>
            </div>
            <Link to="/assistant">
              <Button variant="outline" size="sm" className="gap-1">
                {t('dashboard.openChat')} <ArrowUpRight className="h-3.5 w-3.5" />
              </Button>
            </Link>
          </CardHeader>

          <div className="space-y-2">
            <div className="flex flex-wrap gap-2">
              {tArray<string>('assistant.suggestions')
                .slice(0, 2)
                .map((q) => (
                  <Link
                    key={q}
                    to={`/assistant?q=${encodeURIComponent(q)}`}
                    className="rounded-xl border border-slate-300 bg-[#F8FAFC] px-3 py-2 text-xs font-medium text-slate-700 hover:border-[#166534] dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300"
                  >
                    {q}
                  </Link>
                ))}
            </div>
          </div>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault()
            if (quickQuestion.trim()) {
              navigate(`/assistant?q=${encodeURIComponent(quickQuestion.trim())}`)
            }
          }}
          className="mt-4 flex gap-2"
        >
          <Input
            value={quickQuestion}
            onChange={(e) => setQuickQuestion(e.target.value)}
            placeholder={t('assistant.placeholder')}
          />
          <Button type="submit">{t('assistant.send')}</Button>
        </form>
      </Card>

      {/* H. FARMING ALERTS (6 cols) */}
      <Card className="lg:col-span-6">
        <CardHeader>
          <div className="flex items-center gap-2">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-amber-50 text-amber-600 dark:bg-amber-950/60 dark:text-amber-300">
              <Bell className="h-5 w-5" />
            </div>
            <CardTitle>{t('dashboard.farmingAlerts')}</CardTitle>
          </div>
          <Badge variant="green">{t('common.verifiedBadge')}</Badge>
        </CardHeader>

        <div className="space-y-2.5">
          {alerts.length === 0 ? (
            <p className="text-xs text-slate-500">{t('common.noData')}</p>
          ) : (
            alerts.slice(0, 4).map((a: any) => (
              <div
                key={a.id}
                className={`flex items-start justify-between gap-3 rounded-xl border p-3 text-xs ${
                  a.is_read
                    ? 'border-slate-300 bg-slate-50/70 opacity-70 dark:border-slate-800 dark:bg-slate-900/50'
                    : 'border-amber-200 bg-amber-50/60 dark:border-amber-900/60 dark:bg-amber-950/30'
                }`}
              >
                <div className="space-y-1">
                  <div className="flex items-center gap-1.5 font-bold text-slate-900 dark:text-white">
                    <AlertTriangle className="h-3.5 w-3.5 text-amber-600" />
                    <span>{a.title}</span>
                  </div>
                  <p className="text-slate-600 dark:text-slate-300">{a.message}</p>
                  <span className="block text-[10px] text-slate-400">
                    {t('common.source')}: {a.source}
                  </span>
                </div>
                {!a.is_read && (
                  <button
                    type="button"
                    onClick={() => markReadMutation.mutate(a.id)}
                    className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-slate-300 bg-white px-2 py-1 text-[11px] font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                  >
                    <Check className="h-3 w-3" /> {t('dashboard.markRead')}
                  </button>
                )}
              </div>
            ))
          )}
        </div>
      </Card>

      {/* I. RECENT ACTIVITIES (6 cols) */}
      <Card className="lg:col-span-6">
        <CardHeader>
          <CardTitle>{t('dashboard.recentActivities')}</CardTitle>
          <Link to="/farms">
            <Button variant="outline" size="sm">
              + {t('dashboard.logActivity')}
            </Button>
          </Link>
        </CardHeader>

        <div className="space-y-2.5">
          {(overview?.recent_activities || []).length === 0 ? (
            <p className="text-xs text-slate-500">{t('common.noData')}</p>
          ) : (
            overview.recent_activities.map((act: any) => (
              <div
                key={act.id}
                className="flex items-center justify-between rounded-xl border border-slate-300 bg-[#F8FAFC] p-3 text-xs dark:border-slate-800 dark:bg-slate-900"
              >
                <div>
                  <span className="font-bold text-slate-900 dark:text-white">{act.title}</span>
                  <span className="block text-slate-500">{act.activity_type}</span>
                </div>
                <div className="text-right">
                  <Badge variant="outline">{act.status}</Badge>
                  <span className="mt-1 block text-[10px] text-slate-400">{act.activity_date}</span>
                </div>
              </div>
            ))
          )}
        </div>
      </Card>
    </div>
  )
}
