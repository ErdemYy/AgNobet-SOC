param(
    [Parameter(Mandatory)][string] $Path,
    [switch] $Create
)

$ErrorActionPreference = 'Stop'
$identity = [Security.Principal.WindowsIdentity]::GetCurrent().User
$system = [Security.Principal.SecurityIdentifier]::new('S-1-5-18')
$allowed = @($identity.Value, $system.Value)

for ($parent = Split-Path -Parent $Path; $parent; $parent = Split-Path -Parent $parent) {
    if (!(Test-Path -LiteralPath $parent -PathType Container) -or
        ((Get-Item -LiteralPath $parent -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'Unsafe parent path'
    }
}

if (!(Test-Path -LiteralPath $Path) -and $Create) {
    $acl = [Security.AccessControl.DirectorySecurity]::new()
    $acl.SetOwner($identity)
    $acl.SetAccessRuleProtection($true, $false)
    foreach ($sid in @($identity, $system)) {
        $rule = [Security.AccessControl.FileSystemAccessRule]::new(
            $sid, 'FullControl', 'ContainerInherit,ObjectInherit', 'None', 'Allow')
        $acl.AddAccessRule($rule)
    }
    [IO.Directory]::CreateDirectory($Path, $acl) | Out-Null
}

$root = Get-Item -LiteralPath $Path -Force
if (!$root.PSIsContainer) { throw 'Invalid secret directory' }
foreach ($item in @($root) + @(Get-ChildItem -LiteralPath $Path -Force)) {
    if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
        ($item.PSIsContainer -and $item.FullName -ne $root.FullName)) {
        throw 'Unexpected secret directory entry'
    }
    $acl = Get-Acl -LiteralPath $item.FullName
    if (($item.FullName -eq $root.FullName -and !$acl.AreAccessRulesProtected) -or
        $acl.GetOwner([Security.Principal.SecurityIdentifier]).Value -notin $allowed) {
        throw 'Unsafe secret owner or inheritance'
    }
    foreach ($entry in $acl.GetAccessRules($true, $true, [Security.Principal.SecurityIdentifier])) {
        if ($entry.AccessControlType -eq 'Allow' -and $entry.IdentityReference.Value -notin $allowed) {
            throw 'Unsafe secret ACL'
        }
    }
}
