import { useEffect, useState } from 'react'
import { api } from '../api'
import type { DifferAccount, Project } from '../types'
import DifferConnect from './DifferConnect'

const when = (iso: string | null) => {
  const d = iso ? new Date(iso) : null
  return d && !isNaN(d.getTime()) ? d.toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' }) : null
}

export default function DifferPublish({ project, onUpdate }: { project: Project; onUpdate: (p: Project) => void }) {
  const { experience: exp, review, publish: pub } = project
  const [caption, setCaption] = useState(pub.caption)
  const [account, setAccount] = useState<DifferAccount | null>(null)
  const [confirming, setConfirming] = useState(false)
  const [busy, setBusy] = useState<'' | 'draft' | 'post'>('')
  const [error, setError] = useState('')

  useEffect(() => { if (!caption && pub.caption) setCaption(pub.caption) }, [pub.caption])
  if (!exp) return null

  const send = async (makePublic: boolean) => {
    setBusy(makePublic ? 'post' : 'draft')
    setError('')
    try {
      onUpdate(await api.publish(project.id, (caption || pub.caption).trim(), makePublic))
      setConfirming(false)
    } catch (e) {
      setError((e as Error).message)
    }
    setBusy('')
  }
  const handle = account?.state === 'connected' ? account.handle : null
  const deadline = when(pub.expires_at)
  const publicUrl = typeof pub.receipt?.url === 'string' ? pub.receipt.url : pub.url
  const link = (href: string | null) => (
    <a className="break-all text-accent underline underline-offset-4" href={href ?? '#'} target="_blank" rel="noreferrer">{href}</a>
  )
  const confirmPost = (
    <div className="mt-4">
      <p className="text-sm text-ink">Post this publicly{handle ? ` as @${handle}` : ' as a guest'}? Anyone with the link will be able to open it.</p>
      <div className="mt-3 flex flex-wrap gap-2">
        <button className="btn btn-primary h-10 px-4 text-[13px]" disabled={Boolean(busy)} onClick={() => send(true)}>{busy === 'post' ? 'Posting…' : 'Yes, post it'}</button>
        <button className="btn h-10 px-4 text-[13px]" disabled={Boolean(busy)} onClick={() => setConfirming(false)}>Cancel</button>
      </div>
    </div>
  )

  if (pub.status === 'posted')
    return pub.guest ? (
      <div>
        <p className="font-serif text-2xl leading-tight">Live by link.</p>
        <p className="mt-2 text-sm text-dim">Anyone with this link can open it: {link(publicUrl)}</p>
        <p className="mt-2 text-sm text-dim">
          It was posted as a guest. Claim it{deadline ? ` before ${deadline}` : ''} to keep it and add it to the feed, using this private link (don’t share it): {link(pub.url)}
        </p>
      </div>
    ) : (
      <div>
        <p className="font-serif text-2xl leading-tight">Posted on Differ{pub.handle ? ` as @${pub.handle}` : ''}.</p>
        <p className="mt-2 text-sm text-dim">It is public: anyone with this link can open it. {link(pub.url)}</p>
      </div>
    )

  if (pub.status === 'draft')
    return pub.url ? (
      <div>
        <p className="font-serif text-2xl leading-tight">A draft, not posted yet.</p>
        <p className="mt-2 text-sm text-dim">
          {pub.guest
            ? <>Only you can see it. Open this private link to look at it and post it{deadline ? ` before ${deadline}` : ''}: </>
            : <>Only you can see it{pub.handle ? `, on @${pub.handle}` : ''}: </>}
          {link(pub.url)}
        </p>
        {error && <p className="mt-3 text-sm text-err">{error}</p>}
        {confirming ? confirmPost : (
          <button className="btn btn-primary mt-4 h-10 px-4 text-[13px]" onClick={() => setConfirming(true)}>Post it now</button>
        )}
      </div>
    ) : (
      <div>
        <p className="font-serif text-2xl leading-tight">Simulated draft. Nothing was uploaded.</p>
        <p className="mt-2 text-sm text-dim">Differ is not set up on this VYBE server. Export the .zip and drop it on Differ’s Create page.</p>
      </div>
    )

  const blocked = !review?.passed || pub.status === 'publishing' || !caption.trim() || project.status === 'running'
  return (
    <div>
      <DifferConnect bare onAccount={setAccount} />
      <label className="mt-5 block border-t border-line pt-5">
        <span className="mb-2 flex justify-between text-sm text-dim">
          <span>Caption, in your words</span>
          <span className="font-mono text-[11px]">{caption.length}/200</span>
        </span>
        <textarea className="field" rows={2} maxLength={200} value={caption} onChange={(e) => setCaption(e.target.value)} />
      </label>
      <p className="mt-3 text-sm text-dim">
        {pub.check ? 'Differ’s checker accepted the bundle' : 'Bundle'}: {exp.files} files, {Math.round(exp.bytes / 1024)} KB.{' '}
        {handle ? `It goes to @${handle}.` : 'With no account connected it goes up as a guest, with a private link to claim it later.'} A draft stays private until you post it.
      </p>
      {pub.status === 'error' && (
        <p className="mt-3 text-sm text-err">Differ did not accept the upload: {pub.error} Your bundle is unchanged; fix the cause and try again.</p>
      )}
      {error && <p className="mt-3 text-sm text-err">{error}</p>}
      {confirming ? confirmPost : (
        <div className="mt-4 flex flex-wrap gap-2">
          <button className="btn btn-primary h-10 px-4 text-[13px]" disabled={blocked || Boolean(busy)} onClick={() => setConfirming(true)}>Post to Differ</button>
          <button className="btn h-10 px-4 text-[13px]" disabled={blocked || Boolean(busy)} onClick={() => send(false)}>{busy === 'draft' ? 'Uploading…' : 'Save as draft'}</button>
        </div>
      )}
    </div>
  )
}
