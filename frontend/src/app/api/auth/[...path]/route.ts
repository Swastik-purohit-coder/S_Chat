import { NextRequest, NextResponse } from "next/server";

const BACKEND_BASE_URL = (
  process.env.NEXT_PUBLIC_API_URL?.trim() || "http://127.0.0.1:8001"
).replace(/\/+$/, "");

const ALLOWED_PATHS = new Set([
  "register",
  "login",
  "refresh",
  "logout",
  "me",
]);

async function forwardAuthRequest(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> }
): Promise<NextResponse> {
  const { path } = await context.params;
  const slug = path.join("/");
  if (!ALLOWED_PATHS.has(slug)) {
    return NextResponse.json({ detail: "Not Found" }, { status: 404 });
  }

  const targetUrl = `${BACKEND_BASE_URL}/api/v1/auth/${slug}`;
  const headers = new Headers();

  const contentType = request.headers.get("content-type");
  if (contentType) headers.set("content-type", contentType);

  const authHeader = request.headers.get("authorization");
  if (authHeader) headers.set("authorization", authHeader);

  const cookieHeader = request.headers.get("cookie");
  if (cookieHeader) headers.set("cookie", cookieHeader);

  const body =
    request.method === "GET" || request.method === "HEAD"
      ? undefined
      : await request.text();

  let upstream: Response;
  try {
    upstream = await fetch(targetUrl, {
      method: request.method,
      headers,
      body: body && body.length > 0 ? body : undefined,
      cache: "no-store",
    });
  } catch {
    return NextResponse.json(
      { detail: "Unable to reach the S_Chat backend authentication service." },
      { status: 503 }
    );
  }

  const responseText = await upstream.text();
  const nextResponse = new NextResponse(responseText, {
    status: upstream.status,
    headers: {
      "content-type":
        upstream.headers.get("content-type") || "application/json",
    },
  });

  const getSetCookie = (
    upstream.headers as unknown as { getSetCookie?: () => string[] }
  ).getSetCookie;
  if (typeof getSetCookie === "function") {
    for (const cookie of getSetCookie.call(upstream.headers)) {
      nextResponse.headers.append("set-cookie", cookie);
    }
  } else {
    const singleCookie = upstream.headers.get("set-cookie");
    if (singleCookie) {
      nextResponse.headers.set("set-cookie", singleCookie);
    }
  }

  return nextResponse;
}

export async function GET(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> }
) {
  return forwardAuthRequest(request, context);
}

export async function POST(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> }
) {
  return forwardAuthRequest(request, context);
}

export async function PATCH(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> }
) {
  return forwardAuthRequest(request, context);
}
