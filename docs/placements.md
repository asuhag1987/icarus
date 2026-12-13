# Drafts by placement

Use the [six-placement example](../examples/placements.json) for a private writing comparison. Each job is optional. Keep just the jobs that fit the assignment. This brief uses the generalist writer with the existing independent social editor. It needs host replies or a separately metered model. No account is necessary to write.

```sh
python3 crew.py work examples/placements.json
```

Use the normal work command to return replies. The resulting Work.html contains the public copy, private production notes, proposed reader path and a quality review. Check the facts, language, destination, actual media and intended account. This is a draft review only.

## Optional local export

A completed direct social job with an explicit platform and destination can also produce a local JSON file in the [Postiz draft format](https://docs.postiz.com/public-api/posts/create). This is a file interface. There is no hosted dependency, upstream installation, authentication or submission in Icarus. A real deployment, model and platform access can cost money. No live provider has been tested here.

For the first example job, create a private settings file containing just `{"provider":"linkedin","integration_id":"demo-account"}`. Use placeholder IDs for rehearsals. Never put credentials in this file.

```sh
python3 crew.py --run "$WORK_ID" postiz-draft --job 1 --settings private/account.json
```

The exporter replays the stored responses locally, rejects incomplete or changed work, checks the placement, and writes only the public text and specified settings to a separate draft file. The required date is the original work timestamp. Nothing is scheduled. The integration ID is supplied by the operator and must be independently verified. Keep earlier draft files in place. Further exports to another ID require a fresh job.

| Exact platform in job | Provider | Draft path |
| --- | --- | --- |
| LinkedIn | linkedin | Personal text feed with one approved HTTPS destination in the post |
| Facebook | facebook | Page feed text with the link in the post |
| X | x | One standalone text post with the link, up to 280 characters in the local check |
| Instagram Reels | instagram | One vertical MP4 reference and a bio invitation |
| TikTok | tiktok | One MP4 reference and title. Any future upload would require completion in the app |
| YouTube Shorts | youtube | One MP4 reference, title and private visibility. Use the channel profile for the link |

For video jobs the caption must direct the viewer to an available profile link. An editor checks the wording. The exporter checks the supplied destination against the job, rejects URL-bearing captions and requires a media ID and clean HTTPS MP4 path. It cannot confirm the profile, validate the media bytes, check rights, judge audience or disclosure settings, verify account ownership, or guarantee provider acceptance. Independently check those before any future authorized launch. Local length checks use code points. Provider weighting and encodings can differ.

Example settings for job six follow. For TikTok change the provider and keep the title within 90 characters. For Instagram change the provider and omit the title.

```json
{
  "provider": "youtube",
  "integration_id": "demo-channel",
  "profile_destination": "https://loopcount.example/try",
  "video": {"id":"demo-clip", "path":"https://media.example/sample.mp4"},
  "title": "How slow is slowly?"
}
```

## What we reused

The serializer is an independent implementation of the public [request contract](https://github.com/gitroomhq/postiz-app/blob/3319799348ea81808d7f9bcc83519ddf5095914c/libraries/nestjs-libraries/src/dtos/posts/create.post.dto.ts), [media fields](https://github.com/gitroomhq/postiz-app/blob/3319799348ea81808d7f9bcc83519ddf5095914c/libraries/nestjs-libraries/src/dtos/media/media.dto.ts) and [provider settings](https://github.com/gitroomhq/postiz-app/tree/3319799348ea81808d7f9bcc83519ddf5095914c/libraries/nestjs-libraries/src/dtos/posts/providers-settings). No Postiz code or service runs in the project. Review the [upstream license](https://github.com/gitroomhq/postiz-app/blob/3319799348ea81808d7f9bcc83519ddf5095914c/LICENSE) for separate deployments. [YouTube placement rules](https://support.google.com/youtube/answer/13748639) and the [TikTok distinction between uploading and posting](https://developers.tiktok.com/products/content-posting-api/) inform these review paths.

We compared [Crosspost](https://github.com/humanwhocodes/crosspost) for individual text channels, [Google's Python client](https://github.com/googleapis/google-api-python-client) for resumable video uploads and [PRAW](https://github.com/praw-dev/praw) for Reddit. None covers all six jobs through a common private draft format. For a future authorized single-channel deployment, re-evaluate native clients and their failure handling. A queued upload or timeout cannot establish that the public can see a post. Community replies stay in the [community workflow](community.md) with thread-specific rules and exclusions.
