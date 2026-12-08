import React, { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CheckCircle2, Circle, Pencil, Plus, Sprout, Tractor, Trash2, X } from 'lucide-react'
import { Badge, Button, Card, CardHeader, CardTitle, DistrictSelect, Input, Select } from '@/components/ui/primitives'
import { api } from '@/lib/api'
import { useAuth } from '@/lib/auth'
import { useI18n } from '@/lib/i18n'
import { useIndianLocations } from '@/lib/locations'
import { COMMON_CROPS, GROWING_SEASONS, IRRIGATION_TYPES, SOIL_TYPES, getCurrentIndianSeason } from '@/lib/utils'

export function FarmsPage() {
  const { user } = useAuth()
  const { t } = useI18n()
  const states = useIndianLocations()
  const queryClient = useQueryClient()

  // Farm creation/edit form
  const [editingFarmId, setEditingFarmId] = useState<number | null>(null)
  const [farmName, setFarmName] = useState('')
  const [stateVal, setStateVal] = useState(user?.state || 'Kerala')
  const [districtVal, setDistrictVal] = useState(user?.district || 'Wayanad')
  const [area, setArea] = useState('2.0')
  const [soilType, setSoilType] = useState('Laterite')
  const [irrigation, setIrrigation] = useState('Rainfed')

  // Crop creation form
  const [cropFarmId, setCropFarmId] = useState('')
  const [cropName, setCropName] = useState(COMMON_CROPS[0])
  const [season, setSeason] = useState<string>(getCurrentIndianSeason())

  // Activity form
  const [actTitle, setActTitle] = useState('')
  const [actType, setActType] = useState('Irrigation')

  const farmsQuery = useQuery({ queryKey: ['farms'], queryFn: () => api.get<any[]>('/api/farms') })
  const cropsQuery = useQuery({ queryKey: ['crops'], queryFn: () => api.get<any[]>('/api/farms/crops') })
  const activitiesQuery = useQuery({
    queryKey: ['activities'],
    queryFn: () => api.get<any[]>('/api/farms/activities'),
  })

  const resetFarmForm = () => {
    setEditingFarmId(null)
    setFarmName('')
    setArea('2.0')
    setSoilType('Laterite')
    setIrrigation('Rainfed')
  }

  const saveFarmMutation = useMutation({
    mutationFn: () => {
      const payload = {
        name: farmName,
        state: stateVal,
        district: districtVal,
        area_acres: Number(area),
        soil_type: soilType,
        irrigation_type: irrigation,
      }
      if (editingFarmId !== null) {
        return api.put(`/api/farms/${editingFarmId}`, payload)
      }
      return api.post('/api/farms', payload)
    },
    onSuccess: () => {
      resetFarmForm()
      queryClient.invalidateQueries({ queryKey: ['farms'] })
      queryClient.invalidateQueries({ queryKey: ['dashboard-overview'] })
    },
  })

  const deleteFarmMutation = useMutation({
    mutationFn: (id: number) => api.delete(`/api/farms/${id}`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['farms'] })
      queryClient.invalidateQueries({ queryKey: ['crops'] })
      queryClient.invalidateQueries({ queryKey: ['dashboard-overview'] })
    },
  })

  const createCropMutation = useMutation({
    mutationFn: () =>
      api.post('/api/farms/crops', {
        farm_id: Number(cropFarmId || farmsQuery.data?.[0]?.id),
        crop_name: cropName,
        season,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['crops'] })
      queryClient.invalidateQueries({ queryKey: ['dashboard-overview'] })
    },
  })

  const deleteCropMutation = useMutation({
    mutationFn: (id: number) => api.delete(`/api/farms/crops/${id}`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['crops'] })
      queryClient.invalidateQueries({ queryKey: ['dashboard-overview'] })
    },
  })

  const createActivityMutation = useMutation({
    mutationFn: () =>
      api.post('/api/farms/activities', {
        activity_type: actType,
        title: actTitle,
        status: 'completed',
      }),
    onSuccess: () => {
      setActTitle('')
      queryClient.invalidateQueries({ queryKey: ['activities'] })
      queryClient.invalidateQueries({ queryKey: ['dashboard-overview'] })
    },
  })

  const toggleActivityMutation = useMutation({
    mutationFn: ({ id, status }: { id: number; status: string }) =>
      api.patch(`/api/farms/activities/${id}`, {
        status: status === 'completed' ? 'planned' : 'completed',
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['activities'] })
    },
  })

  const deleteActivityMutation = useMutation({
    mutationFn: (id: number) => api.delete(`/api/farms/activities/${id}`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['activities'] })
      queryClient.invalidateQueries({ queryKey: ['dashboard-overview'] })
    },
  })

  const farms = farmsQuery.data || []

  const startEdit = (farm: any) => {
    setEditingFarmId(farm.id)
    setFarmName(farm.name)
    setStateVal(farm.state)
    setDistrictVal(farm.district)
    setArea(String(farm.area_acres))
    setSoilType(farm.soil_type)
    setIrrigation(farm.irrigation_type)
  }

  return (
    <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
      <Card className="lg:col-span-12">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-50 text-[#166534] dark:bg-emerald-950/60 dark:text-[#84CC16]">
            <Tractor className="h-5 w-5" />
          </div>
          <div>
            <h1 className="font-display text-2xl font-bold">{t('farms.title')}</h1>
            <p className="text-xs text-slate-500">{t('farms.subtitle')}</p>
          </div>
        </div>
      </Card>

      {/* Farms List + Add/Edit Farm */}
      <Card className="lg:col-span-6">
        <CardHeader>
          <CardTitle>{editingFarmId ? t('farms.editFarm') : t('farms.addFarm')}</CardTitle>
          {editingFarmId && (
            <Button size="sm" variant="ghost" onClick={resetFarmForm}>
              <X className="h-4 w-4" /> {t('common.cancel')}
            </Button>
          )}
        </CardHeader>
        {saveFarmMutation.isError && (
          <p role="alert" className="mb-3 rounded-xl border border-red-200 bg-red-50 p-2.5 text-xs font-medium text-red-700 dark:border-red-900 dark:bg-red-950/40 dark:text-red-300">
            {(saveFarmMutation.error as any)?.message || 'Failed to save farm parcel.'}
          </p>
        )}
        <form
          onSubmit={(e: React.FormEvent) => {
            e.preventDefault()
            saveFarmMutation.mutate()
          }}
          className="mb-5 grid grid-cols-1 gap-3 sm:grid-cols-2"
        >
          <Input
            required
            placeholder={t('farms.farmName')}
            value={farmName}
            onChange={(e) => setFarmName(e.target.value)}
            className="sm:col-span-2"
          />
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
          <DistrictSelect
            state={stateVal}
            statesMap={states}
            value={districtVal}
            onChange={setDistrictVal}
            ariaLabel={t('auth.district')}
          />
          <Input type="number" step="0.1" min="0.1" value={area} onChange={(e) => setArea(e.target.value)} />
          <Select value={soilType} onChange={(e) => setSoilType(e.target.value)}>
            {SOIL_TYPES.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </Select>
          <Select value={irrigation} onChange={(e) => setIrrigation(e.target.value)}>
            {IRRIGATION_TYPES.map((i) => (
              <option key={i} value={i}>
                {i}
              </option>
            ))}
          </Select>
          <Button type="submit" disabled={saveFarmMutation.isPending}>
            <Plus className="h-4 w-4" /> {editingFarmId ? t('common.save') : t('farms.addFarm')}
          </Button>
        </form>

        <div className="space-y-2.5">
          {farms.map((f) => (
            <div
              key={f.id}
              className="flex items-center justify-between rounded-xl border border-slate-300 bg-[#F8FAFC] p-3 text-xs dark:border-slate-800 dark:bg-slate-900"
            >
              <div>
                <div className="font-bold text-slate-900 dark:text-white">{f.name}</div>
                <div className="text-slate-500">
                  {f.district}, {f.state} · {f.area_acres} {t('common.acres')} · {f.soil_type} ({f.irrigation_type})
                </div>
              </div>
              <div className="flex items-center gap-1">
                <button
                  type="button"
                  onClick={() => startEdit(f)}
                  className="rounded-lg p-1.5 text-slate-600 hover:bg-slate-200 dark:text-slate-300 dark:hover:bg-slate-800"
                  aria-label="Edit farm"
                >
                  <Pencil className="h-4 w-4" />
                </button>
                <button
                  type="button"
                  onClick={() => deleteFarmMutation.mutate(f.id)}
                  className="rounded-lg p-1.5 text-red-500 hover:bg-red-50 dark:hover:bg-red-950/50"
                  aria-label="Delete farm"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            </div>
          ))}
        </div>
      </Card>

      {/* Crops + Field Activities */}
      <div className="space-y-5 lg:col-span-6">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Sprout className="h-4 w-4 text-[#166534]" /> {t('farms.addCrop')}
            </CardTitle>
          </CardHeader>
          <form
            onSubmit={(e: React.FormEvent) => {
              e.preventDefault()
              createCropMutation.mutate()
            }}
            className="mb-4 grid grid-cols-1 gap-2 sm:grid-cols-3"
          >
            <Select value={cropFarmId || farms[0]?.id || ''} onChange={(e) => setCropFarmId(e.target.value)}>
              {farms.map((f) => (
                <option key={f.id} value={f.id}>
                  {f.name}
                </option>
              ))}
            </Select>
            <Select value={cropName} onChange={(e) => setCropName(e.target.value)}>
              {COMMON_CROPS.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </Select>
            <Select value={season} onChange={(e) => setSeason(e.target.value)}>
              {GROWING_SEASONS.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </Select>
            <Button type="submit" className="sm:col-span-3" disabled={!farms.length || createCropMutation.isPending}>
              + {t('farms.addCrop')}
            </Button>
          </form>
          {createCropMutation.isError && (
            <p role="alert" className="mb-3 text-xs font-medium text-red-600">
              {(createCropMutation.error as any)?.message || 'Failed to add crop.'}
            </p>
          )}

          <div className="flex flex-wrap gap-2">
            {(cropsQuery.data || []).map((c) => (
              <Badge key={c.id} variant="green" className="gap-1.5">
                <span>
                  {c.crop_name} ({c.season})
                </span>
                <button
                  type="button"
                  aria-label={`Remove ${c.crop_name}`}
                  onClick={() => deleteCropMutation.mutate(c.id)}
                  className="ml-1 rounded-full hover:text-red-600"
                >
                  ×
                </button>
              </Badge>
            ))}
          </div>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>{t('farms.addActivity')}</CardTitle>
          </CardHeader>
          <form
            onSubmit={(e: React.FormEvent) => {
              e.preventDefault()
              createActivityMutation.mutate()
            }}
            className="mb-4 flex flex-col gap-2 sm:flex-row"
          >
            <Select className="w-full sm:w-36" value={actType} onChange={(e) => setActType(e.target.value)}>
              {['Irrigation', 'Sowing', 'Composting', 'Scouting', 'Harvest'].map((type) => (
                <option key={type} value={type}>
                  {type}
                </option>
              ))}
            </Select>
            <Input
              required
              placeholder={t('farms.activityPlaceholder')}
              value={actTitle}
              onChange={(e) => setActTitle(e.target.value)}
            />
            <Button type="submit" disabled={createActivityMutation.isPending}>
              {t('common.save')}
            </Button>
          </form>

          {createActivityMutation.isError && (
            <p role="alert" className="mb-2 text-xs font-medium text-red-600">
              {(createActivityMutation.error as any)?.message || 'Failed to save activity.'}
            </p>
          )}

          <div className="space-y-2">
            {(activitiesQuery.data || []).slice(0, 8).map((a) => (
              <div
                key={a.id}
                className="flex items-center justify-between gap-2 rounded-xl border border-slate-300 bg-[#F8FAFC] p-2.5 text-xs dark:border-slate-800 dark:bg-slate-900"
              >
                <div className="flex min-w-0 items-center gap-2">
                  <button
                    type="button"
                    aria-label={`Toggle status for ${a.title}`}
                    onClick={() => toggleActivityMutation.mutate({ id: a.id, status: a.status })}
                    className="shrink-0 text-[#166534] hover:opacity-80 dark:text-[#84CC16]"
                  >
                    {a.status === 'completed' ? (
                      <CheckCircle2 className="h-4 w-4" />
                    ) : (
                      <Circle className="h-4 w-4 text-slate-400" />
                    )}
                  </button>
                  <div className="min-w-0 truncate">
                    <span className={a.status === 'completed' ? 'font-bold' : 'font-bold text-slate-600 dark:text-slate-300'}>
                      {a.title}
                    </span>
                    <span className="ml-2 text-slate-500">({a.activity_type})</span>
                  </div>
                </div>
                <div className="flex shrink-0 items-center gap-2">
                  <span className="text-slate-400">{a.activity_date}</span>
                  <button
                    type="button"
                    aria-label={`Delete activity ${a.title}`}
                    onClick={() => deleteActivityMutation.mutate(a.id)}
                    className="rounded-lg p-1 text-slate-400 hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-950/40"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  )
}
