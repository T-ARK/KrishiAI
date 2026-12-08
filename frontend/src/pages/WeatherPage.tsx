import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { CloudRain, CloudSun, Droplet, Droplets, RefreshCw, Thermometer, Wind } from 'lucide-react'
import { Badge, Button, Card, CardHeader, CardTitle, DistrictSelect, Select } from '@/components/ui/primitives'
import { SpeederLoader } from '@/components/ui/SpeederLoader'
import { api } from '@/lib/api'
import { useAuth } from '@/lib/auth'
import { useI18n } from '@/lib/i18n'
import { useIndianLocations } from '@/lib/locations'

export function WeatherPage() {
  const { user } = useAuth()
  const { t, language } = useI18n()
  const states = useIndianLocations()

  const [stateVal, setStateVal] = useState(user?.state || 'Kerala')
  const [districtVal, setDistrictVal] = useState(user?.district || 'Wayanad')

  const weatherQuery = useQuery({
    queryKey: ['weather-full', stateVal, districtVal, language],
    queryFn: () =>
      api.get<any>(
        `/api/weather/forecast?state=${encodeURIComponent(stateVal)}&district=${encodeURIComponent(districtVal)}&language=${encodeURIComponent(language)}`,
      ),
  })

  const wx = weatherQuery.data

  const handleStateChange = (newState: string) => {
    setStateVal(newState)
    const dists = states[newState] || []
    setDistrictVal(dists[0] || '')
  }

  return (
    <div className="space-y-5">
      <Card>
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
          <div>
            <h1 className="font-display text-2xl font-bold">{t('dashboard.weatherTitle')}</h1>
            <p className="text-xs text-slate-500">
              {wx?.source || 'Open-Meteo Meteorological API'} · {t('weather.realtimeSubtitle')}
            </p>
          </div>

          <div className="flex w-full flex-col gap-2.5 sm:w-auto sm:flex-row sm:flex-wrap sm:items-center">
            <Select className="w-full sm:w-52" value={stateVal} onChange={(e) => handleStateChange(e.target.value)}>
              {Object.keys(states).map((st) => (
                <option key={st} value={st}>
                  {st}
                </option>
              ))}
            </Select>
            <div className="w-full sm:w-52">
              <DistrictSelect
                state={stateVal}
                statesMap={states}
                value={districtVal}
                onChange={setDistrictVal}
                ariaLabel={t('auth.district')}
              />
            </div>
            <Button variant="outline" onClick={() => weatherQuery.refetch()} className="w-full gap-1.5 sm:w-auto">
              <RefreshCw className="h-4 w-4" /> {t('common.retry')}
            </Button>
          </div>
        </div>
      </Card>

      {weatherQuery.isLoading ? (
        <Card>
          <SpeederLoader label={t('common.loading')} />
        </Card>
      ) : weatherQuery.isError ? (
        <Card role="alert" className="border-red-200 bg-red-50 text-red-800 dark:border-red-900 dark:bg-red-950/40 dark:text-red-200">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-sm font-semibold">
              {(weatherQuery.error as any)?.message || t('dashboard.weatherUnavailable')}
            </p>
            <Button variant="outline" size="sm" onClick={() => weatherQuery.refetch()}>
              {t('common.retry')}
            </Button>
          </div>
        </Card>
      ) : !wx?.available ? (
        <Card className="border-amber-200 bg-amber-50 text-amber-900 dark:border-amber-900 dark:bg-amber-950/40 dark:text-amber-200">
          <p className="text-sm font-semibold">{wx?.error_message || t('dashboard.weatherUnavailable')}</p>
        </Card>
      ) : (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
          <Card className="lg:col-span-5">
            <CardHeader>
              <CardTitle>
                {wx.district}, {wx.state}
              </CardTitle>
              <Badge variant="green">{t('common.liveBadge')}</Badge>
            </CardHeader>
            <div className="flex items-center justify-between rounded-2xl bg-[#F8FAFC] p-5 dark:bg-slate-900">
              <div>
                <div className="font-display text-4xl font-extrabold">{wx.temperature_c}°C</div>
                <div className="mt-1 text-sm font-medium text-slate-600 dark:text-slate-300">{wx.condition}</div>
              </div>
              <CloudSun className="h-12 w-12 text-[#166534] dark:text-[#84CC16]" />
            </div>

            <div className="mt-4 grid grid-cols-3 gap-3 text-center text-xs">
              <div className="rounded-xl border border-slate-300 p-3 dark:border-slate-800">
                <Droplets className="mx-auto mb-1 h-4 w-4 text-sky-500" />
                <div className="font-bold">{wx.humidity_pct}%</div>
                <div className="text-slate-500">{t('dashboard.humidity')}</div>
              </div>
              <div className="rounded-xl border border-slate-300 p-3 dark:border-slate-800">
                <CloudRain className="mx-auto mb-1 h-4 w-4 text-indigo-500" />
                <div className="font-bold">{wx.rain_probability_pct}%</div>
                <div className="text-slate-500">{t('dashboard.rainChance')}</div>
              </div>
              <div className="rounded-xl border border-slate-300 p-3 dark:border-slate-800">
                <Wind className="mx-auto mb-1 h-4 w-4 text-emerald-600" />
                <div className="font-bold">{wx.wind_speed_kmh} km/h</div>
                <div className="text-slate-500">{t('dashboard.windSpeed')}</div>
              </div>
            </div>

            {(wx.soil_temperature_c != null ||
              wx.soil_moisture_m3_m3 != null ||
              wx.evapotranspiration_mm != null) && (
              <div className="mt-4">
                <h3 className="mb-2 text-xs font-bold uppercase tracking-wider text-slate-500">
                  {t('weather.soilTelemetry')}
                </h3>
                <div className="grid grid-cols-1 gap-2.5 text-center text-xs sm:grid-cols-3">
                  <div className="rounded-xl border border-slate-300 bg-[#F8FAFC] p-3 dark:border-slate-800 dark:bg-slate-900">
                    <Thermometer className="mx-auto mb-1 h-4 w-4 text-amber-600" />
                    <div className="font-bold">
                      {wx.soil_temperature_c != null ? `${wx.soil_temperature_c}°C` : '—'}
                    </div>
                    <div className="text-slate-500">{t('weather.soilTemp')}</div>
                  </div>
                  <div className="rounded-xl border border-slate-300 bg-[#F8FAFC] p-3 dark:border-slate-800 dark:bg-slate-900">
                    <Droplet className="mx-auto mb-1 h-4 w-4 text-emerald-600" />
                    <div className="font-bold">
                      {wx.soil_moisture_m3_m3 != null
                        ? `${Math.round(wx.soil_moisture_m3_m3 * 100)}%`
                        : '—'}
                    </div>
                    <div className="text-slate-500">{t('weather.soilMoisture')}</div>
                  </div>
                  <div className="rounded-xl border border-slate-300 bg-[#F8FAFC] p-3 dark:border-slate-800 dark:bg-slate-900">
                    <CloudSun className="mx-auto mb-1 h-4 w-4 text-sky-600" />
                    <div className="font-bold">
                      {wx.evapotranspiration_mm != null ? `${wx.evapotranspiration_mm} mm` : '—'}
                    </div>
                    <div className="text-slate-500">{t('weather.evapotranspiration')}</div>
                  </div>
                </div>
              </div>
            )}

            <div className="mt-4 space-y-2">
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                {t('dashboard.weatherAdvisory')}
              </h3>
              {(wx.advisory_notes || []).map((n: string) => (
                <div
                  key={n}
                  className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-3 text-xs text-[#14532D] dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-200"
                >
                  {n}
                </div>
              ))}
            </div>
          </Card>

          <Card className="lg:col-span-7">
            <CardHeader>
              <CardTitle>{t('dashboard.fiveDayForecast')}</CardTitle>
            </CardHeader>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={wx.forecast || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="temp_max_c" name="Max Temp (°C)" fill="#166534" radius={[6, 6, 0, 0]} />
                  <Bar dataKey="rain_probability_pct" name="Rain Prob (%)" fill="#84CC16" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>

            <div className="mt-4 grid grid-cols-1 gap-2.5 sm:grid-cols-5">
              {(wx.forecast || []).map((d: any) => (
                <div
                  key={d.date}
                  className="rounded-xl border border-slate-300 bg-[#F8FAFC] p-3 text-xs dark:border-slate-800 dark:bg-slate-900"
                >
                  <div className="font-bold">{d.date}</div>
                  <div className="mt-1 text-slate-500">{d.condition}</div>
                  <div className="mt-2 font-semibold">
                    {d.temp_min_c}° / {d.temp_max_c}°C
                  </div>
                  <div className="text-sky-600 dark:text-sky-400">
                    {d.rain_probability_pct}% ({d.precipitation_mm}mm)
                  </div>
                  <div className="mt-0.5 text-[11px] text-slate-400">
                    {t('weather.windLabel')} {d.wind_speed_max_kmh} km/h
                  </div>
                </div>
              ))}
            </div>
          </Card>
        </div>
      )}
    </div>
  )
}
