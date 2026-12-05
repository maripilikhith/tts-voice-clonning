import {afterEach,expect,it,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react'
import AudioCleanup from './AudioCleanup'
import {defaults,type Job} from './api'

afterEach(()=>{cleanup();vi.unstubAllGlobals()})
it('creates a new cleaned take at the requested strength and retains a before comparison',async()=>{
  const onJob=vi.fn(),onUpdated=vi.fn(),next={id:'cleaned',status:'queued'}
  const fetch=vi.fn(async()=>({ok:true,json:async()=>next}));vi.stubGlobal('fetch',fetch)
  render(<AudioCleanup job={{id:'old',settings:defaults,cleaned_from:'earlier'} as Job} onJob={onJob} onUpdated={onUpdated}/>)
  fireEvent.change(screen.getByRole('combobox',{name:'Cleanup strength'}),{target:{value:'strong'}})
  fireEvent.click(screen.getByRole('button',{name:'Clean up audio'}))
  await waitFor(()=>expect(onJob).toHaveBeenCalledWith(next))
  expect(fetch).toHaveBeenCalledWith('/api/jobs/old/cleanup',expect.objectContaining({method:'POST',body:JSON.stringify({cleanup:'strong'})}))
  expect(onUpdated).toHaveBeenCalled()
  expect(screen.getByRole('link',{name:'Download previous WAV'})).toHaveAttribute('href','/api/jobs/old/before-cleanup?download=true')
})
it('shows a cleanup failure without replacing the current result',async()=>{
  vi.stubGlobal('fetch',vi.fn(async()=>({ok:false,json:async()=>({detail:'The original speech chunks are missing.'})})))
  const onJob=vi.fn()
  render(<AudioCleanup job={{id:'old',settings:defaults} as Job} onJob={onJob} onUpdated={()=>{}}/>)
  fireEvent.click(screen.getByRole('button',{name:'Clean up audio'}))
  expect(await screen.findByRole('alert')).toHaveTextContent('original speech chunks are missing')
  expect(onJob).not.toHaveBeenCalled()
  expect(screen.getByRole('button',{name:'Clean up audio'})).toBeEnabled()
})
