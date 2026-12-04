import React, { useEffect, useState } from "react";
import { getStoredToken, resolveApiUrl } from "../../api/client";

export const AuthenticatedPhoto: React.FC<{
  photoId: string;
  fileUrl?: string;
  alt: string;
  className?: string;
}> = ({ photoId, fileUrl, alt, className = "h-40 w-full object-cover" }) => {
  const [src, setSrc] = useState<string>("");
  const [loadFailed, setLoadFailed] = useState(false);

  useEffect(() => {
    let active = true;
    let objectUrl = "";
    setLoadFailed(false);
    setSrc("");
    const token = getStoredToken();
    const resolvedUrl = resolveApiUrl(fileUrl || `/photos/${photoId}/file`);

    fetch(resolvedUrl, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    })
      .then((res) => (res.ok ? res.blob() : Promise.reject(new Error(`HTTP ${res.status}`))))
      .then((blob) => {
        if (!active) return;
        objectUrl = URL.createObjectURL(blob);
        setSrc(objectUrl);
      })
      .catch(() => {
        if (active) setLoadFailed(true);
      });

    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [photoId, fileUrl]);

  if (loadFailed) {
    return (
      <div className="flex h-40 items-center justify-center bg-red-50 px-2 text-center text-xs font-medium text-red-600">
        Unable to load image
      </div>
    );
  }
  if (!src) {
    return (
      <div className="flex h-40 items-center justify-center bg-slate-100 text-xs text-slate-400">
        Loading image...
      </div>
    );
  }
  return <img src={src} alt={alt} className={className} />;
};
