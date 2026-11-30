import { documentTypeLabel, formatAmount, formatDate, languageName } from '../lib/format'
import { NO_NOTICES, type AnalysisNotices } from '../lib/notices'
import type { AnalysisResult } from '../lib/schema'
import { Card, EmptyValue } from './Card'
import {
  AlertIcon,
  CalendarIcon,
  CoinsIcon,
  FileIcon,
  ListIcon,
  SparkIcon,
  TagIcon,
  UsersIcon,
} from './icons'
import { JsonPanel } from './JsonPanel'
import { ShowMore } from './ShowMore'

interface ResultViewProps {
  result: AnalysisResult
  notices?: AnalysisNotices
}

export function ResultView({ result, notices = NO_NOTICES }: ResultViewProps) {
  const { document: doc, entities } = result
  const { ocrPages, unreadPages } = notices

  return (
    <div className="results">
      {/* Nagłówek dokumentu */}
      <section className="card doc-header" aria-labelledby="doc-title">
        <div className="doc-header-top">
          <span className="file-badge">
            <FileIcon />
          </span>
          <div className="doc-header-text">
            <span className="type-pill">{documentTypeLabel(doc.type)}</span>
            <h2 id="doc-title">{doc.title ?? doc.fileName}</h2>
          </div>
        </div>
        <dl className="meta-grid">
          <div>
            <dt>Plik</dt>
            <dd className="break">{doc.fileName}</dd>
          </div>
          <div>
            <dt>Strony</dt>
            <dd>{doc.pages}</dd>
          </div>
          <div>
            <dt>Język</dt>
            <dd>{languageName(doc.language)}</dd>
          </div>
          <div>
            <dt>Data dokumentu</dt>
            <dd>{doc.date ? formatDate(doc.date) : '—'}</dd>
          </div>
        </dl>
        {ocrPages.length > 0 && (
          <p className="notice">
            <AlertIcon width={16} height={16} />
            {ocrPages.length === 1 ? 'Strona' : 'Strony'} {ocrPages.join(', ')}{' '}
            {ocrPages.length === 1 ? 'była skanem' : 'były skanami'} – tekst odczytano z obrazu
            (OCR) i może zawierać błędy.
          </p>
        )}
        {unreadPages.length > 0 && (
          <p className="notice">
            <AlertIcon width={16} height={16} />
            Nie udało się odczytać{' '}
            {unreadPages.length === 1 ? 'zeskanowanej strony' : 'zeskanowanych stron'}{' '}
            {unreadPages.join(', ')} – nie zostały uwzględnione w analizie.
          </p>
        )}
        {notices.truncated && (
          <p className="notice">
            <AlertIcon width={16} height={16} /> Dokument był bardzo długi – przeanalizowano jego
            początkową część.
          </p>
        )}
      </section>

      <Card title="Podsumowanie" icon={<SparkIcon />} className="span-2">
        <p className="summary">{result.summary}</p>
      </Card>

      <Card title="Kluczowe punkty" icon={<ListIcon />} count={result.keyPoints.length}>
        <ul className="key-points">
          {result.keyPoints.map((point, i) => (
            <li key={i}>{point}</li>
          ))}
        </ul>
      </Card>

      <Card
        title="Podmioty i osoby"
        icon={<UsersIcon />}
        count={entities.organizations.length + entities.people.length}
      >
        <h4 className="subheading">Organizacje</h4>
        {entities.organizations.length ? (
          <ul className="chips">
            {entities.organizations.map((org, i) => (
              <li key={`${i}-${org}`} className="chip">
                {org}
              </li>
            ))}
          </ul>
        ) : (
          <EmptyValue />
        )}
        <h4 className="subheading">Osoby</h4>
        {entities.people.length ? (
          <ul className="chips">
            {entities.people.map((person, i) => (
              <li key={`${i}-${person}`} className="chip chip-person">
                {person}
              </li>
            ))}
          </ul>
        ) : (
          <EmptyValue />
        )}
      </Card>

      <Card title="Kwoty" icon={<CoinsIcon />} count={result.amounts.length}>
        {result.amounts.length ? (
          <ShowMore
            items={result.amounts}
            initial={8}
            render={(amounts) => (
              <ul className="rows">
                {amounts.map((amount, i) => (
                  <li key={i} className="row">
                    <span className="row-context">{amount.context}</span>
                    <span className="row-value">{formatAmount(amount)}</span>
                  </li>
                ))}
              </ul>
            )}
          />
        ) : (
          <EmptyValue />
        )}
      </Card>

      <Card title="Daty" icon={<CalendarIcon />} count={result.dates.length}>
        {result.dates.length ? (
          <ShowMore
            items={result.dates}
            initial={8}
            render={(dates) => (
              <ul className="rows">
                {dates.map((d, i) => (
                  <li key={i} className="row">
                    <span className="row-context">{d.context}</span>
                    <time className="row-value" dateTime={d.date}>
                      {formatDate(d.date)}
                    </time>
                  </li>
                ))}
              </ul>
            )}
          />
        ) : (
          <EmptyValue />
        )}
      </Card>

      <Card title="Słowa kluczowe" icon={<TagIcon />} className="span-2">
        {result.keywords.length ? (
          <ul className="chips">
            {result.keywords.map((keyword, i) => (
              <li key={`${i}-${keyword}`} className="chip chip-keyword">
                #{keyword}
              </li>
            ))}
          </ul>
        ) : (
          <EmptyValue />
        )}
      </Card>

      <div className="span-2">
        <JsonPanel result={result} />
      </div>
    </div>
  )
}
