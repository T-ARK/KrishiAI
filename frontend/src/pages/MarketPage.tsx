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
import { AlertCircle, Store } from 'lucide-react'
import { Badge, Button, Card, CardHeader, CardTitle, Input, Select } from '@/components/ui/primitives'
import { SpeederLoader } from '@/components/ui/SpeederLoader'
import { api } from '@/lib/api'
import { useI18n } from '@/lib/i18n'

export function MarketPage() {
  const { t } = useI18n()

  const [stateFilter, setStateFilter] = useState('')
  const [districtFilter, setDistrictFilter] = useState('')
  const [commodityFilter, setCommodityFilter] = useState('')
  const [marketFilter, setMarketFilter] = useState('')

  const metaQuery = useQuery({
    queryKey: ['market-meta'],
    queryFn: () => api.get<{ commodities: string[]; states: string[]; markets: string[] }>('/api/market/commodities'),
  })

  const pricesQuery = useQuery({
    queryKey: ['market-prices', stateFilter, districtFilter, commodityFilter, marketFilter],
    queryFn: () => {
      const params = new URLSearchParams()
      if (stateFilter) params.set('state', stateFilter)
      if (districtFilter) params.set('district', districtFilter)
      if (commodityFilter) params.set('commodity', commodityFilter)
      if (marketFilter) params.set('market', marketFilter)
      return api.get<any>(`/api/market/prices?${params.toString()}`)
    },
  })

  const data = pricesQuery.data
  const items = data?.items || []

  const resetAll = () => {
    setStateFilter('')
    setDistrictFilter('')
    setCommodityFilter('')
    setMarketFilter('')
  }

  return (
    <div className="space-y-5">
      <Card>
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div className="flex items-center gap-2.5">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-amber-50 text-amber-700 dark:bg-amber-950/60 dark:text-amber-300">
              <Store className="h-5 w-5" />
            </div>
            <div>
              <h1 className="font-display text-2xl font-bold">{t('market.title')}</h1>
              <p className="text-xs text-slate-500">{t('market.subtitle')}</p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <Badge variant="green">
              {data?.source_label?.includes('AGMARKNET')
                ? t('market.liveAgmarknet')
                : data?.is_demo_data
                  ? t('common.benchmarkBadge')
                  : t('market.liveBenchmark')}
            </Badge>
          </div>
        </div>

        {data?.notice && (
          <div className="mt-4 flex items-start gap-2 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-900 dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-200">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{data.notice}</span>
          </div>
        )}

        <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <Select value={stateFilter} onChange={(e) => setStateFilter(e.target.value)}>
            <option value="">{t('market.allStates')}</option>
            {(metaQuery.data?.states || []).map((st) => (
              <option key={st} value={st}>
                {st}
              </option>
            ))}
          </Select>

          <Select value={commodityFilter} onChange={(e) => setCommodityFilter(e.target.value)}>
            <option value="">{t('market.allCommodities')}</option>
            {(metaQuery.data?.commodities || []).map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </Select>

          <Input
            placeholder={t('auth.district')}
            value={districtFilter}
            onChange={(e) => setDistrictFilter(e.target.value)}
          />

          <Input
            placeholder={t('market.marketFilter')}
            value={marketFilter}
            onChange={(e) => setMarketFilter(e.target.value)}
          />

          <Button variant="outline" onClick={resetAll}>
            {t('common.reset')}
          </Button>
        </div>
      </Card>

      {pricesQuery.isLoading ? (
        <Card>
          <SpeederLoader label={t('common.loading')} />
        </Card>
      ) : pricesQuery.isError ? (
        <Card role="alert" className="border-red-200 bg-red-50 text-red-800 dark:border-red-900 dark:bg-red-950/40 dark:text-red-200">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-sm font-semibold">
              {(pricesQuery.error as any)?.message || 'Could not load market prices right now.'}
            </span>
            <Button variant="outline" size="sm" onClick={() => pricesQuery.refetch()}>
              {t('common.retry')}
            </Button>
          </div>
        </Card>
      ) : items.length === 0 ? (
        <Card className="text-center">
          <p className="text-sm text-slate-600 dark:text-slate-300">{t('market.noMatches')}</p>
          <Button variant="outline" size="sm" onClick={resetAll} className="mt-3">
            {t('common.reset')}
          </Button>
        </Card>
      ) : (
        <>
          <Card>
            <CardHeader>
              <CardTitle>{t('market.chartTitle')}</CardTitle>
            </CardHeader>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={items.slice(0, 10)}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="commodity" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="min_price" name="Min Price" fill="#94A3B8" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="modal_price" name="Modal Price" fill="#166534" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="max_price" name="Max Price" fill="#84CC16" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Card>

          <Card>
            <div className="mb-3 flex items-center justify-between text-xs text-slate-500">
              <span>
                {t('common.source')}: {data?.source_label}
              </span>
              <span>
                {t('common.lastUpdated')}: {data?.last_updated ? new Date(data.last_updated).toLocaleString() : '—'}
              </span>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-300 text-slate-500 dark:border-slate-800">
                    <th className="py-2.5 font-semibold">{t('market.commodity')}</th>
                    <th className="py-2.5 font-semibold">{t('market.marketName')}</th>
                    <th className="py-2.5 font-semibold">{t('market.state')}</th>
                    <th className="py-2.5 font-semibold">{t('market.minPrice')}</th>
                    <th className="py-2.5 font-semibold">{t('market.maxPrice')}</th>
                    <th className="py-2.5 font-semibold">{t('market.modalPrice')}</th>
                    <th className="py-2.5 font-semibold">{t('market.date')}</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {items.map((row: any) => (
                    <tr key={row.id}>
                      <td className="py-3 font-bold text-slate-900 dark:text-white">
                        {row.commodity}
                        {row.variety && (
                          <span className="ml-1 text-[11px] font-normal text-slate-400">({row.variety})</span>
                        )}
                      </td>
                      <td className="py-3">
                        {row.market}, {row.district}
                      </td>
                      <td className="py-3">{row.state}</td>
                      <td className="py-3">₹{row.min_price}</td>
                      <td className="py-3">₹{row.max_price}</td>
                      <td className="py-3 font-bold text-[#166534] dark:text-[#84CC16]">
                        ₹{row.modal_price} <span className="text-[10px] font-normal text-slate-400">{row.unit}</span>
                      </td>
                      <td className="py-3 text-slate-500">{row.price_date}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      )}
    </div>
  )
}
