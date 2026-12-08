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
import { AlertCircle, CloudSun, Sprout } from 'lucide-react'
import { Badge, Button, Card, CardHeader, CardTitle, Input, Select } from '@/components/ui/primitives'
import { SpeederLoader } from '@/components/ui/SpeederLoader'
import { api } from '@/lib/api'
import { useAuth } from '@/lib/auth'
import { useI18n } from '@/lib/i18n'
import { useIndianLocations } from '@/lib/locations'
import { IRRIGATION_TYPES, SOIL_TYPES } from '@/lib/utils'

export function CropAdvisorPage() {
  const { user } = useAuth()
  const { t, language } = useI18n()
  const states = useIndianLocations()
  const queryClient = useQueryClient()

  const [stateVal, setStateVal] = useState(user?.state || 'Kerala')
  const [districtVal, setDistrictVal] = useState(user?.district || 'Wayanad')
  const [soilType, setSoilType] = useState('Laterite')
  const [season, setSeason] = useState('Kharif')
  const [irrigation, setIrrigation] = useState('Moderate')
  const [farmSize, setFarmSize] = useState('2.5')
  const [soilPh, setSoilPh] = useState('6.0')
  const [temperatureC, setTemperatureC] = useState('26')
  const [rainfallMm, setRainfallMm] = useState('1600')
  const [fillingWeather, setFillingWeather] = useState(false)
  const [selectedHistory, setSelectedHistory] = useState<any>(null)

  const historyQuery = useQuery({
    queryKey: ['crop-history'],
    queryFn: () => api.get<any[]>('/api/crops/history'),
  })

  const recommendMutation = useMutation({
    mutationFn: () =>
      api.post<any>('/api/crops/recommend', {
        state: stateVal,
        district: districtVal,
        soil_type: soilType,
        season,
        irrigation_availability: irrigation,
        farm_size_acres: Number(farmSize),
        soil_ph: soilPh ? Number(soilPh) : null,
        temperature_c: temperatureC ? Number(temperatureC) : null,
        rainfall_mm: rainfallMm ? Number(rainfallMm) : null,
        language,
      }),
    onSuccess: (data) => {
      setSelectedHistory(null)
      queryClient.invalidateQueries({ queryKey: ['crop-history'] })
      return data
    },
  })

  const fillFromLiveWeather = async () => {
    setFillingWeather(true)
    try {
      const wx = await api.get<any>(
        `/api/weather/current?state=${encodeURIComponent(stateVal)}&district=${encodeURIComponent(districtVal)}`,
      )
      if (wx?.available && wx.temperature_c !== null) {
        setTemperatureC(String(Math.round(wx.temperature_c)))
      }
    } finally {
      setFillingWeather(false)
    }
  }

  const recs = recommendMutation.data?.recommendations || selectedHistory?.recommended_crops || []

  return (
    <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
      <Card className="lg:col-span-4">
        <CardHeader>
          <div className="flex items-center gap-2">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-50 text-[#166534] dark:bg-emerald-950/60 dark:text-[#84CC16]">
              <Sprout className="h-5 w-5" />
            </div>
            <div>
              <CardTitle>{t('cropAdvisor.title')}</CardTitle>
              <p className="text-xs text-slate-500">{t('cropAdvisor.subtitle')}</p>
            </div>
          </div>
        </CardHeader>

        <form
          onSubmit={(e: React.FormEvent) => {
            e.preventDefault()
            recommendMutation.mutate()
          }}
          className="space-y-3.5"
        >
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold">{t('auth.state')}</label>
              <Select
                value={stateVal}
                onChange={(e) => {
                  setStateVal(e.target.value)
                  setDistrictVal(states[e.target.value]?.[0] || '')
                }}
              >
                {Object.keys(states).map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">{t('auth.district')}</label>
              <Input
                list="crop-advisor-districts"
                required
                value={districtVal}
                onChange={(e) => setDistrictVal(e.target.value)}
                placeholder={t('auth.district')}
              />
              <datalist id="crop-advisor-districts">
                {(states[stateVal] || []).map((d) => (
                  <option key={d} value={d} />
                ))}
              </datalist>
            </div>
          </div>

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
              <label className="mb-1 block text-xs font-semibold">{t('cropAdvisor.season')}</label>
              <Select value={season} onChange={(e) => setSeason(e.target.value)}>
                {['Kharif', 'Rabi', 'Zaid', 'Perennial', 'All'].map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </Select>
              <p className="mt-1 text-[10px] leading-relaxed text-slate-500">
                {t('cropAdvisor.seasonNote')}
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold">{t('cropAdvisor.irrigation')}</label>
              <Select value={irrigation} onChange={(e) => setIrrigation(e.target.value)}>
                {IRRIGATION_TYPES.map((i) => (
                  <option key={i} value={i}>
                    {i}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">{t('cropAdvisor.soilPh')}</label>
              <Input type="number" step="0.1" value={soilPh} onChange={(e) => setSoilPh(e.target.value)} />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs font-semibold">{t('cropAdvisor.temperature')}</label>
              <Input type="number" value={temperatureC} onChange={(e) => setTemperatureC(e.target.value)} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">{t('cropAdvisor.rainfall')}</label>
              <Input type="number" value={rainfallMm} onChange={(e) => setRainfallMm(e.target.value)} />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">{t('common.acres')}</label>
              <Input type="number" step="0.1" value={farmSize} onChange={(e) => setFarmSize(e.target.value)} />
            </div>
          </div>

          <Button
            type="button"
            variant="outline"
            size="sm"
            className="w-full"
            disabled={fillingWeather}
            onClick={fillFromLiveWeather}
          >
            <CloudSun className="h-4 w-4" />
            {fillingWeather ? t('common.loading') : t('cropAdvisor.fillWeather')}
          </Button>

          {recommendMutation.isError && (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-700 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{(recommendMutation.error as any)?.message || 'Failed to compute crop rankings.'}</span>
            </div>
          )}

          <Button type="submit" size="lg" className="w-full" disabled={recommendMutation.isPending}>
            {recommendMutation.isPending ? t('common.loading') : t('cropAdvisor.recommendBtn')}
          </Button>
        </form>
      </Card>

      <Card className="lg:col-span-8">
        <CardHeader>
          <div>
            <CardTitle>{t('cropAdvisor.rankingsTitle')}</CardTitle>
            <p className="text-xs text-slate-500">
              {recommendMutation.data?.scoring_methodology || t('cropAdvisor.subtitle')}
            </p>
          </div>
        </CardHeader>

        {recommendMutation.isPending ? (
          <SpeederLoader label={t('common.loading')} />
        ) : recs.length > 0 ? (
          <div className="space-y-5">
            <div className="h-52 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={recs} layout="vertical" margin={{ left: 30 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis type="number" domain={[0, 100]} tick={{ fontSize: 11 }} />
                  <YAxis dataKey="crop_name" type="category" width={120} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="suitability_score" name="Suitability (%)" fill="#166534" radius={[0, 6, 6, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>

            <div className="space-y-3">
              {recs.map((crop: any) => (
                <div
                  key={crop.crop_name}
                  className="rounded-2xl border border-slate-300 bg-[#F8FAFC] p-4 dark:border-slate-800 dark:bg-slate-900"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-base font-bold">{crop.crop_name}</h3>
                    <div className="flex items-center gap-2">
                      <Badge variant="outline">{crop.growing_season}</Badge>
                      <Badge variant="green">
                        {t('cropAdvisor.suitabilityScore')}: {crop.suitability_score}%
                      </Badge>
                    </div>
                  </div>
                  <p className="mt-2 text-xs leading-relaxed text-slate-600 dark:text-slate-300">
                    {crop.explanation}
                  </p>

                  {crop.score_breakdown && (
                    <div className="mt-3 grid grid-cols-2 gap-2 text-center text-[10px] sm:grid-cols-5">
                      {[
                        [t('cropAdvisor.factorSoil'), crop.score_breakdown.soil_match],
                        [t('cropAdvisor.factorSeason'), crop.score_breakdown.season_match],
                        [t('cropAdvisor.factorTemp'), crop.score_breakdown.temperature_fit],
                        [t('cropAdvisor.factorWater'), crop.score_breakdown.water_fit],
                        [t('cropAdvisor.factorPh'), crop.score_breakdown.ph_fit],
                      ].map(([label, score]) => (
                        <div key={String(label)} className="rounded-lg bg-white p-2 dark:bg-slate-950">
                          <div className="font-semibold text-slate-500">{label}</div>
                          <div className="mt-0.5 font-bold text-[#166534] dark:text-[#84CC16]">{score}%</div>
                        </div>
                      ))}
                    </div>
                  )}

                  <div className="mt-3 grid grid-cols-1 gap-2 text-[11px] text-slate-500 sm:grid-cols-2">
                    <div>
                      <strong>{t('cropAdvisor.waterNeed')}:</strong> {crop.water_requirements}
                    </div>
                    <div>
                      <strong>{t('cropAdvisor.soilNeed')}:</strong> {crop.soil_requirements} (pH {crop.ideal_ph_range})
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        ) : (
          <div className="flex min-h-[200px] flex-col items-center justify-center text-center text-slate-500">
            <Sprout className="mb-2 h-9 w-9 text-slate-300" />
            <p className="text-sm">{t('cropAdvisor.subtitle')}</p>
          </div>
        )}

        {(historyQuery.data || []).length > 0 && (
          <div className="mt-6 border-t border-slate-300 pt-4 dark:border-slate-800">
            <h3 className="mb-3 text-xs font-bold uppercase tracking-wider text-slate-500">
              {t('cropAdvisor.historyTitle')}
            </h3>
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
              {(historyQuery.data || []).slice(0, 4).map((h: any) => (
                <button
                  key={h.id}
                  type="button"
                  onClick={() => setSelectedHistory(h)}
                  className="rounded-xl border border-slate-300 bg-[#F8FAFC] p-3 text-left text-xs transition hover:border-[#166534] dark:border-slate-800 dark:bg-slate-900"
                >
                  <div className="font-bold text-slate-900 dark:text-white">
                    {h.input_params?.state} · {h.input_params?.soil_type} ({h.input_params?.season})
                  </div>
                  <div className="mt-0.5 text-slate-500">
                    {(h.recommended_crops || [])
                      .slice(0, 3)
                      .map((c: any) => c.crop_name)
                      .join(', ')}
                  </div>
                </button>
              ))}
            </div>
          </div>
        )}
      </Card>
    </div>
  )
}
