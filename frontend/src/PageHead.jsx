import { metadata, schemaText } from "./search.js";

export default function PageHead({ path }) {
  const { title, canonical, meta, schema } = metadata(path);
  return (
    <>
      <title>{title}</title>
      {canonical && <link rel="canonical" href={canonical} />}
      {Object.entries(meta).map(([key, content]) => key.startsWith("og:")
        ? <meta key={key} property={key} content={content} />
        : <meta key={key} name={key} content={content} />
      )}
      {schema && <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: schemaText(schema) }} />}
    </>
  );
}
