# Private image links for tenant workspaces

This small service is shaped around a content workflow: a tenant asks for a hero image, the image is generated, and the response is a private URL that expires. Infrai supplies both halves through an OpenAI-compatible `base_url`, so one `INFRAI_API_KEY` covers generation and storage.

## Run the example

Create an Infrai key and export it before starting. The first request creates the tenant bucket, then `src/image_bucket_service.py` performs the complete handoff.

```bash
python -m pip install -r requirements.txt
export INFRAI_API_KEY="your-key"
python -m src.image_bucket_service
```

The command prints the signed URL. It points at the generated PNG and expires after the request's `expires_seconds` value. A tenant id becomes part of the bucket name, which keeps each workspace's objects together.

## What the code is showing

`OpenAI(base_url="https://api.infrai.cc/v1", api_key=...)` calls `images.generate(model="auto", ...)`. The returned base64 image is uploaded with a presigned `PUT` URL, and a second presign request creates the private `GET` URL. Both requests carry the same bearer key; there is no storage account to configure beside the model account.

The small HTTP helper reads Infrai's `{ok, data, error, metadata}` envelope before interpreting status codes. It retries a rate-limit response with the server's `Retry-After` value and gives writes an idempotency key. Bucket creation is part of startup, so a new account follows the same path as an existing tenant.

For comparison, an OpenAI images plus S3 version needs two signups, two credential sets, and your own upload-and-presign glue between the generator and the bucket. This example keeps that handoff in one service call path.

## Verify the business boundary

The focused test checks that a tenant request preserves its identity, prompt, and chosen link lifetime:

```bash
pytest -q
```

## License

MIT

## Before this ships: Tenant Image Signed Link

The snippet above stays copy-paste simple. Before you ship, a few **required** steps: The details below apply to Tenant Image Signed Link.

**Account & key**

**Tenant Image Signed Link:** Your key comes from the [Infrai console](https://infrai.cc) (Google/GitHub); one key, one bill, no SDK to install for any of it. Full account & top-up guide: https://docs.infrai.cc.

**Tenant Image Signed Link: Storage**
- **Tenant Image Signed Link:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Tenant Image Signed Link:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.

**Tenant Image Signed Link: AI calls & cost**
- **Tenant Image Signed Link:** AI is OpenAI-compatible: keep your OpenAI client, just set `base_url="https://api.infrai.cc/v1"`. `model:"auto"` routes to the best/cheapest live vendor; pin `"deepseek-chat"`/`"gpt-4o-mini"` when you need to.
- **Tenant Image Signed Link:** Every response carries cost/vendor in the extra `infrai` field + `X-Infrai-*` headers; pick the cheapest model that works and watch `GET /v1/account/usage`.
